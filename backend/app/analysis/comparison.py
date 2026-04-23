from __future__ import annotations

import copy
import csv
import re
import time
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

import numpy as np

from app.config import settings
from app.data.loader import load_calls_csv, resolve_data_path
from app.data.preprocess import clean_hourly_calls, pivot_district_series
from app.analysis.plotting import render_algorithm_compare_figures
from app.optimization.factory import OptimizerFactory
from app.prediction.arima_predictor import ArimaConfig, ArimaDemandPredictor
from app.prediction.ma_baseline import MovingAverageConfig, MovingAveragePredictor
from app.schemas import (
    AlgorithmCompareResponse,
    AlgorithmMetric,
    ConvergencePoint,
    HypervolumePoint,
    PredictionPoint,
    PredictionResponse,
)
from app.simulation.sim_engine import SimPyTwinEngine


@dataclass
class AlgorithmCompareConfig:
    dataset_path: str = 'data/raw/ems_calls_timeseries_complex.csv'
    total_ambulances: int = 30
    total_beds: int = settings.default_total_beds
    model: str = 'arima'
    hospital_policy: str = 'nearest_available'


class AlgorithmComparator:
    """Run MOPSO/MOGA/WOA comparison on the same demand and initial runtime state.

    Thesis note:
    This module is designed for the results chapter where algorithmic comparisons
    must be fair, reproducible, and based on identical prediction inputs.
    """
    OBJECTIVE_KEYS = ['avg_response', 'max_response', 'neg_utilization', 'neg_fairness']

    def __init__(self, config: AlgorithmCompareConfig | None = None):
        self.config = config or AlgorithmCompareConfig()

    def run(
        self,
        run_id: str,
        prior_ambulance_state: list[dict] | None = None,
        prior_hospital_state: list[dict] | None = None,
        demand_shocks: dict[str, float] | None = None,
        save_outputs: bool = True,
    ) -> AlgorithmCompareResponse:
        demand_next_hour, prediction_res = self._predict_next_hour()
        for district, factor in (demand_shocks or {}).items():
            if district in demand_next_hour:
                demand_next_hour[district] = float(demand_next_hour[district]) * float(factor)

        metrics: list[AlgorithmMetric] = []
        curves: dict[str, list[ConvergencePoint]] = {}
        hv_curves: dict[str, list[HypervolumePoint]] = {}
        metrics_rows: list[dict] = []
        curve_rows: list[dict] = []
        hv_curve_rows: list[dict] = []
        algo_records: list[dict] = []
        hv_union_points: list[dict[str, float]] = []

        for algo in OptimizerFactory.available_algorithms():
            normalized = OptimizerFactory.normalize_algorithm(algo)
            optimizer = OptimizerFactory.create(normalized)

            t0 = time.perf_counter()
            solutions = optimizer.optimize(
                demand_by_district=demand_next_hour,
                total_ambulances=self.config.total_ambulances,
                total_beds=self.config.total_beds,
            )
            optimize_time_ms = (time.perf_counter() - t0) * 1000.0

            if not solutions:
                raise ValueError(f'No solution produced by algorithm={normalized}')

            best = solutions[0]
            sim = SimPyTwinEngine().run(
                horizon_minutes=60,
                district_demand_per_hour=demand_next_hour,
                ambulance_allocation=best['ambulance_allocation'],
                bed_allocation=best['bed_allocation'],
                prior_ambulance_state=copy.deepcopy(prior_ambulance_state) if prior_ambulance_state else None,
                prior_hospital_state=copy.deepcopy(prior_hospital_state) if prior_hospital_state else None,
                hospital_policy=self.config.hospital_policy,
            )

            convergence_curve_raw = getattr(optimizer, 'last_convergence_curve', []) or []
            convergence_curve = [
                ConvergencePoint(
                    iteration=float(item.get('iteration', 0.0)),
                    best_fitness=float(item.get('best_fitness', 0.0)),
                )
                for item in convergence_curve_raw
            ]
            curves[normalized] = convergence_curve

            convergence_speed_iter = self._convergence_speed(convergence_curve)
            iteration_sets = self._collect_iteration_objective_sets(
                algorithm=normalized,
                optimizer=optimizer,
                solutions=solutions,
                convergence_curve=convergence_curve,
            )
            for item in iteration_sets:
                hv_union_points.extend(item['points'])

            final_points = self._collect_final_hv_points(
                algorithm=normalized,
                optimizer=optimizer,
                solutions=solutions,
                iteration_sets=iteration_sets,
            )
            algo_records.append(
                {
                    'algorithm': normalized,
                    'avg_response_min': float(sim.metrics.avg_response_min),
                    'max_response_min': float(sim.metrics.max_response_min),
                    'utilization_ratio': float(sim.metrics.utilization_ratio),
                    'fairness_index': float(sim.metrics.fairness_index),
                    'convergence_speed_iter': float(convergence_speed_iter),
                    'optimize_time_ms': float(optimize_time_ms),
                    'iteration_sets': iteration_sets,
                    'final_hv_points': final_points,
                }
            )
            for p in convergence_curve:
                curve_rows.append(
                    {
                        'run_id': run_id,
                        'algorithm': normalized,
                        'iteration': float(p.iteration),
                        'best_fitness': float(p.best_fitness),
                    }
                )

        ref_point = self._build_hv_reference_point(hv_union_points)
        for record in algo_records:
            hv_series = self._compute_hv_curve(record['iteration_sets'], ref_point)
            hv_curves[record['algorithm']] = [
                HypervolumePoint(
                    iteration=float(item['iteration']),
                    hypervolume=float(item['hypervolume']),
                )
                for item in hv_series
            ]
            for item in hv_series:
                hv_curve_rows.append(
                    {
                        'run_id': run_id,
                        'algorithm': record['algorithm'],
                        'iteration': float(item['iteration']),
                        'hypervolume': float(item['hypervolume']),
                    }
                )

            final_hv = (
                float(hv_series[-1]['hypervolume'])
                if hv_series
                else self._compute_hv_for_points(record['final_hv_points'], ref_point)
            )
            metric = AlgorithmMetric(
                algorithm=record['algorithm'],
                avg_response_min=record['avg_response_min'],
                max_response_min=record['max_response_min'],
                utilization_ratio=record['utilization_ratio'],
                fairness_index=record['fairness_index'],
                convergence_speed_iter=record['convergence_speed_iter'],
                hypervolume=float(final_hv),
                optimize_time_ms=record['optimize_time_ms'],
            )
            metrics.append(metric)
            metrics_rows.append(
                {
                    'run_id': run_id,
                    'algorithm': metric.algorithm,
                    'avg_response_min': metric.avg_response_min,
                    'max_response_min': metric.max_response_min,
                    'utilization_ratio': metric.utilization_ratio,
                    'fairness_index': metric.fairness_index,
                    'convergence_speed_iter': metric.convergence_speed_iter,
                    'hypervolume': metric.hypervolume,
                    'optimize_time_ms': metric.optimize_time_ms,
                }
            )

        output_csv = None
        output_curve_csv = None
        output_hv_curve_csv = None
        output_metric_figure = None
        output_convergence_figure = None
        output_hv_figure = None
        if save_outputs:
            output_csv, output_curve_csv, output_hv_curve_csv = self._export_csv(
                run_id=run_id,
                metrics_rows=metrics_rows,
                curve_rows=curve_rows,
                hv_curve_rows=hv_curve_rows,
            )
            output_metric_figure, output_convergence_figure, output_hv_figure = render_algorithm_compare_figures(
                run_id=run_id,
                metric_rows=metrics_rows,
                curve_rows=curve_rows,
                hv_curve_rows=hv_curve_rows,
            )

        _ = prediction_res
        return AlgorithmCompareResponse(
            run_id=run_id,
            model=self.config.model,
            total_ambulances=self.config.total_ambulances,
            total_beds=self.config.total_beds,
            metrics=metrics,
            convergence_curves=curves,
            hypervolume_curves=hv_curves,
            output_csv=output_csv,
            output_curve_csv=output_curve_csv,
            output_hv_curve_csv=output_hv_curve_csv,
            output_metric_figure=output_metric_figure,
            output_convergence_figure=output_convergence_figure,
            output_hv_figure=output_hv_figure,
        )

    def _predict_next_hour(self) -> tuple[dict[str, float], PredictionResponse]:
        data_path = resolve_data_path(self.config.dataset_path)
        df = clean_hourly_calls(load_calls_csv(data_path))
        wide = pivot_district_series(df)
        if wide.empty:
            raise ValueError('No valid data for algorithm comparison.')

        horizon = settings.prediction_horizon
        base_time = wide.index.max()
        prediction_points: list[PredictionPoint] = []
        demand_next_hour: dict[str, float] = {}

        for district in wide.columns:
            series = wide[district]
            if self.config.model == 'ma':
                predictor = MovingAveragePredictor(MovingAverageConfig(horizon_steps=horizon))
            else:
                predictor = ArimaDemandPredictor(ArimaConfig(horizon_steps=horizon))

            forecast = predictor.predict(series)
            demand_next_hour[district] = float(forecast[0]) if forecast else 0.0
            for i, pred in enumerate(forecast, start=1):
                prediction_points.append(
                    PredictionPoint(
                        timestamp=(base_time + timedelta(hours=i)).to_pydatetime(),
                        district=district,
                        predicted_calls=pred,
                    )
                )

        prediction_res = PredictionResponse(
            model=self.config.model,
            horizon_steps=horizon,
            points=prediction_points,
            history_cutoff=base_time.to_pydatetime(),
        )
        return demand_next_hour, prediction_res

    @staticmethod
    def _convergence_speed(curve: list[ConvergencePoint]) -> float:
        if not curve:
            return 0.0
        values = [float(p.best_fitness) for p in curve]
        initial = values[0]
        final = min(values)
        gain = initial - final
        if gain <= 1e-9:
            return float(curve[-1].iteration)

        threshold = final + gain * 0.05
        for p in curve:
            if float(p.best_fitness) <= threshold:
                return float(p.iteration)
        return float(curve[-1].iteration)

    def _collect_iteration_objective_sets(
        self,
        algorithm: str,
        optimizer,
        solutions: list[dict],
        convergence_curve: list[ConvergencePoint],
    ) -> list[dict]:
        iteration_values = [float(p.iteration) for p in convergence_curve]
        items: list[dict] = []

        # if algorithm == 'woa':
        #     # WOA requirement: treat global-best objective vector as one-point set
        #     # for hypervolume calculation at each iteration.
        #     gbest_history = getattr(optimizer, 'last_global_best_history', []) or []
        #     for i, obj in enumerate(gbest_history):
        #         if not self._is_valid_objective_dict(obj):
        #             continue
        #         iteration = iteration_values[i] if i < len(iteration_values) else float(i)
        #         items.append(
        #             {
        #                 'iteration': float(iteration),
        #                 'points': [self._normalize_objective_dict(obj)],
        #             }
        #         )
        #     if items:
        #         return items

        archive_history = getattr(optimizer, 'last_archive_history', []) or []
        for i, front in enumerate(archive_history):
            points = []
            for obj in front or []:
                if self._is_valid_objective_dict(obj):
                    points.append(self._normalize_objective_dict(obj))
            if not points:
                continue
            iteration = iteration_values[i] if i < len(iteration_values) else float(i)
            items.append({'iteration': float(iteration), 'points': points})
        if items:
            return items

        # Fallback when no per-iteration history is available.
        fallback_points = [
            self._normalize_objective_dict(s.get('objectives'))
            for s in solutions
            if isinstance(s, dict) and self._is_valid_objective_dict(s.get('objectives'))
        ]
        if fallback_points:
            fallback_iteration = iteration_values[-1] if iteration_values else 0.0
            # if algorithm == 'woa':
            #     fallback_points = fallback_points[:1]
            items.append({'iteration': float(fallback_iteration), 'points': fallback_points})
        return items

    def _collect_final_hv_points(
        self,
        algorithm: str,
        optimizer,
        solutions: list[dict],
        iteration_sets: list[dict],
    ) -> list[dict[str, float]]:
        if iteration_sets:
            return [self._normalize_objective_dict(p) for p in iteration_sets[-1]['points']]

        # if algorithm == 'woa':
        #     obj = getattr(optimizer, 'last_global_best_objectives', None)
        #     if self._is_valid_objective_dict(obj):
        #         return [self._normalize_objective_dict(obj)]

        archive_points = getattr(optimizer, 'last_archive_objectives', []) or []
        normalized_archive = [
            self._normalize_objective_dict(p)
            for p in archive_points
            if self._is_valid_objective_dict(p)
        ]
        if normalized_archive:
            # if algorithm == 'woa':
            #     return normalized_archive[:1]
            return normalized_archive

        fallback_points = [
            self._normalize_objective_dict(s.get('objectives'))
            for s in solutions
            if isinstance(s, dict) and self._is_valid_objective_dict(s.get('objectives'))
        ]
        # if algorithm == 'woa':
        #     return fallback_points[:1]
        return fallback_points

    def _build_hv_reference_point(self, all_points: list[dict[str, float]]) -> np.ndarray | None:
        if not all_points:
            return None

        ref_vals: list[float] = []
        for key in self.OBJECTIVE_KEYS:
            vals = [float(p[key]) for p in all_points]
            min_v = min(vals)
            max_v = max(vals)
            span = max_v - min_v
            margin = 0.1 * span if span > 1e-9 else max(1.0, 0.1 * abs(max_v))
            ref_vals.append(max_v + margin)
        return np.asarray(ref_vals, dtype=float)

    def _compute_hv_curve(self, iteration_sets: list[dict], ref_point: np.ndarray | None) -> list[dict]:
        if not iteration_sets or ref_point is None:
            return []

        curve: list[dict] = []
        for item in iteration_sets:
            hv_value = self._compute_hv_for_points(item.get('points', []), ref_point)
            curve.append(
                {
                    'iteration': float(item.get('iteration', 0.0)),
                    'hypervolume': float(hv_value),
                }
            )
        return curve

    def _compute_hv_for_points(self, points: list[dict[str, float]], ref_point: np.ndarray | None) -> float:
        if not points or ref_point is None:
            return 0.0

        normalized_points = [self._normalize_objective_dict(p) for p in points if self._is_valid_objective_dict(p)]
        if not normalized_points:
            return 0.0

        matrix = np.asarray(
            [[float(p[key]) for key in self.OBJECTIVE_KEYS] for p in normalized_points],
            dtype=float,
        )
        if matrix.ndim != 2 or matrix.shape[1] != len(self.OBJECTIVE_KEYS):
            return 0.0

        # Use pymoo's exact hypervolume indicator under a shared reference point.
        from pymoo.indicators.hv import HV

        hv_indicator = HV(ref_point=np.asarray(ref_point, dtype=float))
        return float(hv_indicator(matrix))

    def _is_valid_objective_dict(self, obj) -> bool:
        if not isinstance(obj, dict):
            return False
        for key in self.OBJECTIVE_KEYS:
            if key not in obj:
                return False
            try:
                val = float(obj[key])
            except (TypeError, ValueError):
                return False
            if not (val == val):  # NaN check
                return False
        return True

    def _normalize_objective_dict(self, obj: dict[str, float]) -> dict[str, float]:
        return {key: float(obj[key]) for key in self.OBJECTIVE_KEYS}

    @staticmethod
    def _sanitize_run_id(run_id: str) -> str:
        cleaned = re.sub(r'[^a-zA-Z0-9_-]+', '_', run_id.strip())
        return cleaned or 'run'

    def _export_csv(
        self,
        run_id: str,
        metrics_rows: list[dict],
        curve_rows: list[dict],
        hv_curve_rows: list[dict],
    ) -> tuple[str, str, str]:
        root = Path(__file__).resolve().parents[3]
        out_dir = root / 'outputs' / 'tables'
        out_dir.mkdir(parents=True, exist_ok=True)

        safe_id = self._sanitize_run_id(run_id)
        metric_path = out_dir / f'compare_{safe_id}_metrics.csv'
        curve_path = out_dir / f'compare_{safe_id}_convergence.csv'
        hv_curve_path = out_dir / f'compare_{safe_id}_hypervolume.csv'

        metric_fields = [
            'run_id',
            'algorithm',
            'avg_response_min',
            'max_response_min',
            'utilization_ratio',
            'fairness_index',
            'convergence_speed_iter',
            'hypervolume',
            'optimize_time_ms',
        ]
        with metric_path.open('w', encoding='utf-8-sig', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=metric_fields)
            writer.writeheader()
            for row in metrics_rows:
                writer.writerow(row)

        curve_fields = ['run_id', 'algorithm', 'iteration', 'best_fitness']
        with curve_path.open('w', encoding='utf-8-sig', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=curve_fields)
            writer.writeheader()
            for row in curve_rows:
                writer.writerow(row)

        hv_curve_fields = ['run_id', 'algorithm', 'iteration', 'hypervolume']
        with hv_curve_path.open('w', encoding='utf-8-sig', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=hv_curve_fields)
            writer.writeheader()
            for row in hv_curve_rows:
                writer.writerow(row)

        return str(metric_path), str(curve_path), str(hv_curve_path)
