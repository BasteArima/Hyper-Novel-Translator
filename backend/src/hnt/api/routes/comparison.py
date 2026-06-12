"""Model-comparison endpoint (Stage 4.4): translate one segment with N models."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from hnt.comparison.service import (
    SegmentNotFoundError,
    VariantSpec,
    compare_segment,
)
from hnt.projects.manager import NoProjectOpenError, OpenProject, get_project_manager

router = APIRouter(prefix="/comparison", tags=["comparison"])


def _project() -> OpenProject:
    try:
        return get_project_manager().require_current()
    except NoProjectOpenError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No project open") from exc


class VariantSpecModel(BaseModel):
    provider_id: int
    model: str


class CompareRequest(BaseModel):
    segment_id: int
    variants: list[VariantSpecModel]


class VariantResultModel(BaseModel):
    provider_id: int
    provider_label: str
    model: str
    text: str
    prompt_tokens: int
    completion_tokens: int
    cost: float
    error: str | None


@router.post("/segment", response_model=list[VariantResultModel])
async def compare(data: CompareRequest) -> list[VariantResultModel]:
    if not data.variants:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "No variants requested")
    try:
        results = await compare_segment(
            _project().sessionmaker,
            segment_id=data.segment_id,
            variants=[VariantSpec(provider_id=v.provider_id, model=v.model) for v in data.variants],
        )
    except SegmentNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Segment not found") from exc
    return [VariantResultModel(**vars(r)) for r in results]
