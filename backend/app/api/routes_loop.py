from fastapi import APIRouter, Query

from app.config import settings
from app.schemas import EventInjectRequest, EventInjectResponse, LoopResponse
from app.twin.loop_runner import loop_runner

router = APIRouter(prefix='/loop', tags=['loop'])


@router.post('/run-cycle', response_model=LoopResponse)
def run_cycle(
    model: str = Query(default='arima', pattern='^(arima|ma)$'),
    algorithm: str = Query(default='mopso', pattern='^(mopso|moga|woa)$'),
    dataset_path: str = Query(default='data/raw/ems_calls_timeseries_complex.csv'),
    total_ambulances: int = Query(default=30, ge=5),
    total_beds: int = Query(default=settings.default_total_beds, ge=50),
    hospital_policy: str = Query(default='nearest_available', pattern='^(nearest_available|most_available|score)$'),
) -> LoopResponse:
    return loop_runner.run_cycle(
        model=model,
        algorithm=algorithm,
        dataset_path=dataset_path,
        total_ambulances=total_ambulances,
        total_beds=total_beds,
        hospital_policy=hospital_policy,
    )


@router.post('/inject-event', response_model=EventInjectResponse)
def inject_event(req: EventInjectRequest) -> EventInjectResponse:
    return loop_runner.inject_event(
        district=req.district,
        intensity=req.intensity,
        duration_cycles=req.duration_cycles,
    )
