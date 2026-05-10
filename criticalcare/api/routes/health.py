"""GET /health — liveness + Antigravity reachability."""

from fastapi import APIRouter
from pydantic import BaseModel

from criticalcare.config import settings
from criticalcare.retrieval.antigravity import AntigravityProvider

router = APIRouter()


class HealthResponse(BaseModel):
    status: str
    llm_provider: str
    antigravity_url: str
    antigravity_reachable: bool
    degraded_mode: bool


@router.get("/health", response_model=HealthResponse)
async def get_health() -> HealthResponse:
    ag = AntigravityProvider()
    reachable = await ag.is_available()
    return HealthResponse(
        status="ok",
        llm_provider=settings.llm_provider,
        antigravity_url=settings.antigravity_url,
        antigravity_reachable=reachable,
        degraded_mode=not reachable,
    )
