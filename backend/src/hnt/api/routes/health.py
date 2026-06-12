"""Health / liveness endpoint."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from hnt import __version__

router = APIRouter(tags=["system"])


class HealthResponse(BaseModel):
    status: str
    name: str
    version: str


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    """Liveness probe used by the desktop shell to know the API is ready."""
    return HealthResponse(status="ok", name="HyperNovelTranslator", version=__version__)
