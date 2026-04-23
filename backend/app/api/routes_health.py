from fastapi import APIRouter

from app.schemas import HealthResponse

router = APIRouter(prefix='/health', tags=['health'])


@router.get('', response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status='ok', service='digital-twin-ems-backend')
