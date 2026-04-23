from fastapi import APIRouter

from app.schemas import SimulationRequest, SimulationResponse
from app.simulation.sim_engine import SimPyTwinEngine

router = APIRouter(prefix='/simulation', tags=['simulation'])


@router.post('/run', response_model=SimulationResponse)
def run_simulation(req: SimulationRequest) -> SimulationResponse:
    engine = SimPyTwinEngine()
    return engine.run(
        horizon_minutes=req.horizon_minutes,
        district_demand_per_hour=req.district_demand_per_hour,
        ambulance_allocation=req.ambulance_allocation,
        bed_allocation=req.bed_allocation,
    )
