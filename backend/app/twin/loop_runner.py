from __future__ import annotations

import copy
from datetime import timedelta
from app.config import settings
from app.core.constraints import allocate_with_caps
from app.data.loader import load_calls_csv, resolve_data_path
from app.data.preprocess import clean_hourly_calls, pivot_district_series
from app.optimization.factory import OptimizerFactory
from app.prediction.arima_predictor import ArimaConfig, ArimaDemandPredictor
from app.prediction.ma_baseline import MovingAverageConfig, MovingAveragePredictor
from app.schemas import (
    EventInjectResponse,
    FeedbackDecision,
    FeedbackTriggerReason,
    LoopResponse,
    OptimizationSolution,
    PredictionPoint,
    PredictionResponse,
)
from app.simulation.sim_engine import SimPyTwinEngine
from app.twin.feedback_controller import FeedbackController
from app.twin.state_manager import TwinStateManager


class ClosedLoopRunner:
    """Orchestrates thesis-required loop: predict -> optimize -> simulate -> feedback."""

    def __init__(self):
        self.state_manager = TwinStateManager()
        self.feedback = FeedbackController()
        self.optimizers: dict[str, object] = {}
        self.sim_engine = SimPyTwinEngine()

    def inject_event(self, district: str, intensity: float, duration_cycles: int) -> EventInjectResponse:
        self.state_manager.inject_shock(district, intensity, duration_cycles)
        return EventInjectResponse(
            status='ok',
            district=district,
            intensity=float(intensity),
            duration_cycles=int(duration_cycles),
        )

    def run_cycle(
        self,
        model: str = 'arima',
        algorithm: str = 'mopso',
        dataset_path: str = 'data/raw/ems_calls_timeseries_complex.csv',
        total_ambulances: int = 30,
        total_beds: int = settings.default_total_beds,
        hospital_policy: str = 'nearest_available',
    ) -> LoopResponse:
        data_path = resolve_data_path(dataset_path)
        df = clean_hourly_calls(load_calls_csv(data_path))
        wide = pivot_district_series(df)
        if wide.empty:
            raise ValueError('No valid data for closed-loop cycle.')

        horizon = settings.prediction_horizon
        min_history_points = max(12, horizon * 4)
        reserve_cycles = max(12, horizon * 4)
        available_times = [
            ts.to_pydatetime() if hasattr(ts, 'to_pydatetime') else ts
            for ts in wide.index
        ]
        history_cursor = self.state_manager.get_or_init_history_cursor(
            available_times,
            min_history_points=min_history_points,
            reserve_cycles=reserve_cycles,
        )
        history_wide = wide.loc[:history_cursor]
        if history_wide.empty:
            history_wide = wide.iloc[:1]
        base_time = history_wide.index.max()
        history_cutoff = base_time.to_pydatetime() if hasattr(base_time, 'to_pydatetime') else base_time

        prediction_points: list[PredictionPoint] = []
        demand_next_hour: dict[str, float] = {}
        shocks = self.state_manager.get_active_shocks()

        for district in history_wide.columns:
            series = history_wide[district]
            if model == 'ma':
                predictor = MovingAveragePredictor(MovingAverageConfig(horizon_steps=horizon))
            else:
                predictor = ArimaDemandPredictor(ArimaConfig(horizon_steps=horizon))

            forecast = predictor.predict(series)
            multiplier = float(shocks.get(district, 1.0))
            demand_next_hour[district] = (float(forecast[0]) if forecast else 0.0) * multiplier
            for i, pred in enumerate(forecast, start=1):
                prediction_points.append(
                    PredictionPoint(
                        timestamp=(base_time + timedelta(hours=i)).to_pydatetime(),
                        district=district,
                        predicted_calls=float(pred) * multiplier,
                    )
                )

        prediction_res = PredictionResponse(
            model=model,
            horizon_steps=horizon,
            points=prediction_points,
            history_cutoff=history_cutoff,
        )

        prior_amb_state, prior_hos_state = self.state_manager.get_runtime_state()

        baseline_best = self._best_solution(demand_next_hour, total_ambulances, total_beds, algorithm)
        baseline_sim = self.sim_engine.run(
            horizon_minutes=60,
            district_demand_per_hour=demand_next_hour,
            ambulance_allocation=baseline_best['ambulance_allocation'],
            bed_allocation=baseline_best['bed_allocation'],
            prior_ambulance_state=copy.deepcopy(prior_amb_state),
            prior_hospital_state=copy.deepcopy(prior_hos_state),
            hospital_policy=hospital_policy,
        )

        baseline_metrics_dict = baseline_sim.metrics.model_dump()
        feedback_eval = self.feedback.evaluate(baseline_metrics_dict)
        feedback_triggered = bool(feedback_eval['triggered'])
        baseline_score = float(feedback_eval['score'])
        baseline_solution = self._build_optimization_solution(baseline_best, baseline_sim, total_beds)

        best = baseline_best
        sim_res = baseline_sim
        metrics_dict = baseline_metrics_dict
        opt_solution = baseline_solution
        feedback_applied = False
        candidate_solution: OptimizationSolution | None = None
        candidate_metrics = None
        candidate_score = None
        decision_note = '系统运行稳定，无需重优化。'
        stress_multiplier = 1.1

        if feedback_triggered:
            stressed_demand = {k: v * stress_multiplier for k, v in demand_next_hour.items()}
            candidate = self._best_solution(stressed_demand, total_ambulances, total_beds, algorithm)
            candidate_eval_sim = self.sim_engine.run(
                horizon_minutes=60,
                district_demand_per_hour=demand_next_hour,
                ambulance_allocation=candidate['ambulance_allocation'],
                bed_allocation=candidate['bed_allocation'],
                prior_ambulance_state=copy.deepcopy(prior_amb_state),
                prior_hospital_state=copy.deepcopy(prior_hos_state),
                hospital_policy=hospital_policy,
            )
            candidate_metrics = candidate_eval_sim.metrics
            candidate_metrics_dict = candidate_metrics.model_dump()
            candidate_score = float(self.feedback.score(candidate_metrics_dict))
            candidate_solution = self._build_optimization_solution(candidate, candidate_eval_sim, total_beds)

            should_apply = candidate_score < baseline_score
            if abs(candidate_score - baseline_score) <= 1e-9:
                should_apply = candidate_metrics.avg_response_min < baseline_sim.metrics.avg_response_min

            if should_apply:
                best = candidate
                sim_res = candidate_eval_sim
                metrics_dict = candidate_metrics_dict
                opt_solution = candidate_solution
                feedback_applied = True
                decision_note = (
                    f'触发反馈重优化，候选方案在原始预测负载下将反馈综合罚分从'
                    f'{baseline_score:.3f}降至{candidate_score:.3f}，已采纳。'
                )
            else:
                decision_note = (
                    f'触发反馈重优化，但候选方案在原始预测负载下反馈综合罚分'
                    f'{candidate_score:.3f}未优于基线{baseline_score:.3f}，保留原方案。'
                )

        self.state_manager.update_metrics(metrics_dict)
        self.state_manager.set_runtime_state(
            [x.model_dump() for x in sim_res.ambulance_state],
            [x.model_dump() for x in sim_res.hospital_beds],
        )
        self.state_manager.advance_history_cursor(
            available_times,
            min_history_points=min_history_points,
            reserve_cycles=reserve_cycles,
        )
        cycle_id = self.state_manager.next_cycle()
        feedback_summary = FeedbackDecision(
            triggered=feedback_triggered,
            applied=feedback_applied,
            compare_metric='feedback_score',
            stress_multiplier=stress_multiplier,
            baseline_score=baseline_score,
            candidate_score=candidate_score,
            reasons=[FeedbackTriggerReason(**item) for item in feedback_eval['reasons']],
            baseline_solution=baseline_solution,
            candidate_solution=candidate_solution,
            baseline_metrics=baseline_sim.metrics,
            candidate_metrics=candidate_metrics,
            decision_note=decision_note,
        )

        return LoopResponse(
            cycle_id=cycle_id,
            prediction=prediction_res,
            optimization=opt_solution,
            simulation=sim_res,
            feedback_triggered=feedback_triggered,
            feedback=feedback_summary,
            active_shocks=shocks,
            note=decision_note,
        )

    def _best_solution(
        self,
        demand_by_district: dict[str, float],
        total_ambulances: int,
        total_beds: int,
        algorithm: str = 'mopso',
    ) -> dict:
        optimizer = self._get_optimizer(algorithm)
        candidates = optimizer.optimize(
            demand_by_district=demand_by_district,
            total_ambulances=total_ambulances,
            total_beds=total_beds,
        )
        if not candidates:
            raise ValueError('Optimizer produced no candidate solution.')
        return candidates[0]

    def _get_optimizer(self, algorithm: str):
        normalized = OptimizerFactory.normalize_algorithm(algorithm)
        if normalized not in self.optimizers:
            self.optimizers[normalized] = OptimizerFactory.create(normalized)
        return self.optimizers[normalized]

    def _build_optimization_solution(self, best: dict, sim_res, total_beds: int) -> OptimizationSolution:
        policy_hospital_bed_allocation = self._derive_policy_hospital_allocation(sim_res, total_beds)
        return OptimizationSolution(
            ambulance_allocation=best['ambulance_allocation'],
            bed_allocation=best['bed_allocation'],
            hospital_bed_allocation=policy_hospital_bed_allocation,
            objectives=best['objectives'],
        )

    def _derive_policy_hospital_allocation(self, sim_res, total_beds: int) -> dict[str, int]:
        """Derive hospital-level bed allocation from this cycle's policy-driven arrivals."""
        hospitals = list(sim_res.hospital_beds or [])
        if not hospitals:
            return {}

        counts_by_id: dict[str, float] = {h.id: 1.0 for h in hospitals}
        for evt in sim_res.timeline_events or []:
            if evt.event_type != 'arrive_hospital':
                continue
            hid = str(evt.hospital_id or '')
            if hid in counts_by_id:
                counts_by_id[hid] += 1.0

        weights = [counts_by_id[h.id] for h in hospitals]
        caps = [max(0, int(h.beds_total)) for h in hospitals]
        alloc = allocate_with_caps(weights, max(0, int(total_beds)), caps)
        return {hospitals[i].name: int(alloc[i]) for i in range(len(hospitals))}


loop_runner = ClosedLoopRunner()
