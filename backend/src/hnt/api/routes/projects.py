"""Project lifecycle endpoints."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func

from hnt import backup
from hnt.db.project_models import Chapter, Segment
from hnt.exporting.service import UnsupportedExportFormatError, export_book
from hnt.importing.service import UnsupportedFormatError, import_book, parse_file
from hnt.projects import recent
from hnt.projects.manager import (
    InvalidProjectError,
    NoProjectOpenError,
    ProjectExistsError,
    ProjectNotFoundError,
    get_project_manager,
)
from hnt.projects.schemas import (
    ProjectCreate,
    ProjectInfo,
    ProjectOpen,
    RecentProjectInfo,
)
from hnt.stats.service import book_stats

router = APIRouter(prefix="/projects", tags=["projects"])


@router.post("", response_model=ProjectInfo, status_code=status.HTTP_201_CREATED)
async def create_project(data: ProjectCreate) -> ProjectInfo:
    try:
        return get_project_manager().create(data)
    except ProjectExistsError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, f"Project already exists: {exc}") from exc


@router.post("/open", response_model=ProjectInfo)
async def open_project(data: ProjectOpen) -> ProjectInfo:
    try:
        return get_project_manager().open(data.path)
    except ProjectNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Project not found: {exc}") from exc
    except InvalidProjectError as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, f"Not a valid project: {exc}"
        ) from exc


@router.post("/close", status_code=status.HTTP_204_NO_CONTENT)
async def close_project() -> None:
    get_project_manager().close()


@router.get("/current", response_model=ProjectInfo)
async def current_project() -> ProjectInfo:
    try:
        return get_project_manager().require_current().info
    except NoProjectOpenError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No project open") from exc


@router.get("/recent", response_model=list[RecentProjectInfo])
async def recent_projects() -> list[RecentProjectInfo]:
    return recent.list_recent()


class ImportRequest(BaseModel):
    path: str


class ImportResult(BaseModel):
    chapters: int
    segments: int


@router.post("/import", response_model=ImportResult)
async def import_document(data: ImportRequest) -> ImportResult:
    try:
        project = get_project_manager().require_current()
    except NoProjectOpenError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No project open") from exc

    source = Path(data.path)
    if not source.exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"File not found: {source}")
    try:
        book = parse_file(source)
    except UnsupportedFormatError as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, f"Unsupported format: {exc}"
        ) from exc

    chapters, segments = import_book(book, project.sessionmaker)
    return ImportResult(chapters=chapters, segments=segments)


class ExportRequest(BaseModel):
    path: str


@router.post("/export")
async def export_document(data: ExportRequest) -> dict[str, str]:
    try:
        project = get_project_manager().require_current()
    except NoProjectOpenError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No project open") from exc
    target = Path(data.path)
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        export_book(project.sessionmaker, target)
    except UnsupportedExportFormatError as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, f"Unsupported export format: {exc}"
        ) from exc
    return {"path": str(target)}


class ChapterOutline(BaseModel):
    id: int
    position: int
    title: str | None
    segment_count: int


@router.get("/outline", response_model=list[ChapterOutline])
async def outline() -> list[ChapterOutline]:
    try:
        project = get_project_manager().require_current()
    except NoProjectOpenError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No project open") from exc

    with project.sessionmaker() as session:
        counts: dict[int, int] = {}
        for chapter_id, count in (
            session.query(Segment.chapter_id, func.count(Segment.id))
            .group_by(Segment.chapter_id)
            .all()
        ):
            counts[chapter_id] = count
        chapters = session.query(Chapter).order_by(Chapter.position).all()
        return [
            ChapterOutline(
                id=ch.id,
                position=ch.position,
                title=ch.title,
                segment_count=counts.get(ch.id, 0),
            )
            for ch in chapters
        ]


class BackupResult(BaseModel):
    path: str


@router.post("/backup", response_model=BackupResult)
async def backup_current() -> BackupResult:
    try:
        project = get_project_manager().require_current()
    except NoProjectOpenError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No project open") from exc
    dest = backup.create_backup(project.path)
    return BackupResult(path=str(dest))


class BookStatsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    segments_total: int
    segments_translated: int
    prompt_tokens: int
    completion_tokens: int
    cost: float
    projected_total_cost: float


@router.get("/stats", response_model=BookStatsResponse)
async def project_stats() -> BookStatsResponse:
    try:
        project = get_project_manager().require_current()
    except NoProjectOpenError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No project open") from exc
    return BookStatsResponse.model_validate(book_stats(project.sessionmaker))


@router.get("/backups", response_model=list[str])
async def list_backups() -> list[str]:
    try:
        project = get_project_manager().require_current()
    except NoProjectOpenError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No project open") from exc
    return [str(p) for p in backup.list_backups(project.path)]
