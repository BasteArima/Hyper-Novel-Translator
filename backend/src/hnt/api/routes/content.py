"""Editor endpoints: chapter segments and manual translation edits."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, ConfigDict

from hnt.content.service import SegmentNotFoundError, chapter_segments, save_translation
from hnt.content.versions import VersionNotFoundError, list_versions, restore_version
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


class VersionModel(BaseModel):
    version_no: int
    content: str
    note: str | None
    created_at: str


@router.get("/segments/{segment_id}/versions", response_model=list[VersionModel])
async def get_versions(segment_id: int) -> list[VersionModel]:
    project = _require_project()
    return [VersionModel(**vars(v)) for v in list_versions(project.sessionmaker, segment_id)]


@router.post("/segments/{segment_id}/restore/{version_no}", response_model=SegmentViewModel)
async def post_restore(segment_id: int, version_no: int) -> SegmentViewModel:
    project = _require_project()
    try:
        view = restore_version(project.sessionmaker, segment_id, version_no)
    except SegmentNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Segment not found") from exc
    except VersionNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Version not found") from exc
    return SegmentViewModel.model_validate(view)
