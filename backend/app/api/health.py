from fastapi import APIRouter

from ..schemas import HealthResponse

router = APIRouter(prefix="/health", tags=["health"])


@router.get("")
def health_check() -> HealthResponse:
    return HealthResponse(status="ok")
