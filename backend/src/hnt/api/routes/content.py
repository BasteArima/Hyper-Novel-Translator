"""Editor endpoints: chapter segments and manual translation edits."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, ConfigDict

from hnt.content.service import SegmentNotFoundError, chapter_segments, save_translation
from hnt.projects.manager import NoProjectOpenError, OpenProject, get_project_manager

router = APIRouter(tags=["content"])


class SegmentViewModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    position: int
    kind: str
    source_text: str
    status: str
    translation: str | None
    translation_id: int | None


class SaveTranslationRequest(BaseModel):
    content: str


def _require_project() -> OpenProject:
    try:
        return get_project_manager().require_current()
    except NoProjectOpenError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No project open") from exc


@router.get("/chapters/{chapter_id}/segments", response_model=list[SegmentViewModel])
async def get_chapter_segments(chapter_id: int) -> list[SegmentViewModel]:
    project = _require_project()
    views = chapter_segments(project.sessionmaker, chapter_id)
    return [SegmentViewModel.model_validate(v) for v in views]


@router.put("/segments/{segment_id}/translation", response_model=SegmentViewModel)
async def put_translation(segment_id: int, data: SaveTranslationRequest) -> SegmentViewModel:
    project = _require_project()
    try:
        view = save_translation(project.sessionmaker, segment_id, data.content)
    except SegmentNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Segment not found") from exc
    return SegmentViewModel.model_validate(view)
