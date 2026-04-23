from fastapi import APIRouter, HTTPException, Query

from app.optimization.factory import OptimizerFactory
from app.schemas import OptimizationRequest, OptimizationResponse, OptimizationSolution

router = APIRouter(prefix='/optimization', tags=['optimization'])


@router.post('/optimize', response_model=OptimizationResponse)
@router.post('/run', response_model=OptimizationResponse)
def run_optimization(
    req: OptimizationRequest,
    algorithm: str = Query(default='mopso', pattern='^(mopso|moga|woa)$'),
) -> OptimizationResponse:
    try:
        normalized = OptimizerFactory.normalize_algorithm(algorithm)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    optimizer = OptimizerFactory.create(normalized)
    solutions = optimizer.optimize(
        demand_by_district=req.demand_by_district,
        total_ambulances=req.total_ambulances,
        total_beds=req.total_beds,
    )
    parsed = [
        OptimizationSolution(
            ambulance_allocation=s['ambulance_allocation'],
            bed_allocation=s['bed_allocation'],
            hospital_bed_allocation={},
            objectives=s['objectives'],
        )
        for s in solutions
    ]
    return OptimizationResponse(algorithm=normalized.upper(), solutions=parsed)
