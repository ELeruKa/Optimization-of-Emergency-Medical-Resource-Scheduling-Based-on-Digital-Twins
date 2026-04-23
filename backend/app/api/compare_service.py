from __future__ import annotations

from datetime import datetime

from app.analysis.comparison import AlgorithmComparator, AlgorithmCompareConfig
from app.config import settings
from app.schemas import AlgorithmCompareResponse
from app.twin.loop_runner import loop_runner


def run_algorithm_compare(
    run_id: str = '',
    model: str = 'arima',
    dataset_path: str = 'data/raw/ems_calls_timeseries_complex.csv',
    total_ambulances: int = 30,
    total_beds: int = settings.default_total_beds,
    hospital_policy: str = 'nearest_available',
    save_outputs: bool = True,
) -> AlgorithmCompareResponse:
    actual_run_id = run_id.strip() or f'compare_{datetime.now().strftime("%Y%m%d_%H%M%S")}'
    prior_amb_state, prior_hos_state = loop_runner.state_manager.get_runtime_state()
    shocks = loop_runner.state_manager.get_active_shocks()

    comparator = AlgorithmComparator(
        AlgorithmCompareConfig(
            dataset_path=dataset_path,
            total_ambulances=total_ambulances,
            total_beds=total_beds,
            model=model,
            hospital_policy=hospital_policy,
        )
    )
    return comparator.run(
        run_id=actual_run_id,
        prior_ambulance_state=prior_amb_state,
        prior_hospital_state=prior_hos_state,
        demand_shocks=shocks,
        save_outputs=save_outputs,
    )
