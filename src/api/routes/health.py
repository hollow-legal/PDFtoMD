from fastapi import APIRouter

from src.api.models import HealthResponse
from src.config import settings

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", vlm_available=settings.vlm_available)
