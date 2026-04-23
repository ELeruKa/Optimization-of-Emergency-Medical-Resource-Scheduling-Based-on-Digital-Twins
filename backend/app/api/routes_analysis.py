from __future__ import annotations

from fastapi import APIRouter, Query

from app.config import settings
from app.api.compare_service import run_algorithm_compare
from app.schemas import AlgorithmCompareResponse

router = APIRouter(prefix='/analysis', tags=['analysis'])


@router.get('/compare', response_model=AlgorithmCompareResponse)
def compare_algorithms(
    run_id: str = Query(default='', min_length=0),
    model: str = Query(default='arima', pattern='^(arima|ma)$'),
    dataset_path: str = Query(default='data/raw/ems_calls_timeseries_complex.csv'),
    total_ambulances: int = Query(default=30, ge=5),
    total_beds: int = Query(default=settings.default_total_beds, ge=50),
    hospital_policy: str = Query(default='nearest_available', pattern='^(nearest_available|most_available|score)$'),
    save_outputs: bool = Query(default=True),
) -> AlgorithmCompareResponse:
    return run_algorithm_compare(
        run_id=run_id,
        model=model,
        dataset_path=dataset_path,
        total_ambulances=total_ambulances,
        total_beds=total_beds,
        hospital_policy=hospital_policy,
        save_outputs=save_outputs,
    )


@router.post('/run-comparison', response_model=AlgorithmCompareResponse)
def run_comparison_legacy(
    run_id: str = Query(default=''),
    model: str = Query(default='arima', pattern='^(arima|ma)$'),
    save_outputs: bool = Query(default=True),
    dataset_path: str = Query(default='data/raw/ems_calls_timeseries_complex.csv'),
    total_ambulances: int = Query(default=30, ge=5),
    total_beds: int = Query(default=settings.default_total_beds, ge=50),
    hospital_policy: str = Query(default='nearest_available', pattern='^(nearest_available|most_available|score)$'),
) -> AlgorithmCompareResponse:
    # Legacy alias kept for historical scripts and earlier thesis screenshots.
    return run_algorithm_compare(
        run_id=run_id,
        model=model,
        dataset_path=dataset_path,
        total_ambulances=total_ambulances,
        total_beds=total_beds,
        hospital_policy=hospital_policy,
        save_outputs=save_outputs,
    )
