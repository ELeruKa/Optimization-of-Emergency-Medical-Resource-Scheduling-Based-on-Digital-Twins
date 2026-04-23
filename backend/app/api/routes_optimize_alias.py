from fastapi import APIRouter, Query

from app.api.routes_optimization import run_optimization
from app.schemas import OptimizationRequest, OptimizationResponse

router = APIRouter(tags=['optimization'])


@router.post('/optimize', response_model=OptimizationResponse)
def optimize_alias(
    req: OptimizationRequest,
    algorithm: str = Query(default='mopso', pattern='^(mopso|moga|woa)$'),
) -> OptimizationResponse:
    return run_optimization(req=req, algorithm=algorithm)
