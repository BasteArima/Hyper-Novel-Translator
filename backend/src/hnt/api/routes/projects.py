"""Project lifecycle endpoints."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func

from hnt import backup
from hnt.db.project_models import Chapter, Segment
from hnt.exporting.service import (
    UnsupportedExportFormatError,
    export_book,
    supported_export_exts,
)
from hnt.importing.pdf_import import ScannedPdfError
from hnt.importing.service import (
    UnsupportedFormatError,
    import_book,
    import_paths,
    parse_file,
    supported_import_exts,
)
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
from hnt.projects.settings_service import get_settings, update_settings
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


class ForeignLockModel(BaseModel):
    host: str
    opened_at: str


class SyncStatusModel(BaseModel):
    foreign_lock: ForeignLockModel | None


@router.get("/sync-status", response_model=SyncStatusModel)
async def sync_status() -> SyncStatusModel:
    lock = get_project_manager().foreign_lock
    if lock is None:
        return SyncStatusModel(foreign_lock=None)
    return SyncStatusModel(foreign_lock=ForeignLockModel(host=lock.host, opened_at=lock.opened_at))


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


class SupportedFormats(BaseModel):
    import_exts: list[str]
    export_exts: list[str]


@router.get("/formats", response_model=SupportedFormats)
async def list_formats() -> SupportedFormats:
    return SupportedFormats(
        import_exts=supported_import_exts(), export_exts=supported_export_exts()
    )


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
    except ScannedPdfError as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "PDF не содержит текстового слоя (похоже на скан). "
            "Используйте распознавание текста (OCR).",
        ) from exc

    chapters, segments = import_book(book, project.sessionmaker)
    return ImportResult(chapters=chapters, segments=segments)


class BatchImportRequest(BaseModel):
    paths: list[str] = []
    folder: str | None = None


class FileImportResultModel(BaseModel):
    path: str
    ok: bool
    chapters: int
    segments: int
    error: str | None


@router.post("/import-batch", response_model=list[FileImportResultModel])
async def import_batch(data: BatchImportRequest) -> list[FileImportResultModel]:
    try:
        project = get_project_manager().require_current()
    except NoProjectOpenError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No project open") from exc

    targets: list[Path] = [Path(p) for p in data.paths]
    if data.folder:
        folder = Path(data.folder)
        if not folder.is_dir():
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"Folder not found: {folder}")
        exts = set(supported_import_exts())
        targets.extend(
            sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in exts)
        )
    if not targets:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "No files to import")

    results = import_paths(targets, project.sessionmaker)
    return [FileImportResultModel(**vars(r)) for r in results]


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


class OverlayRequest(BaseModel):
    source_pdf: str
    path: str
    mode: str = "shrink"  # "shrink" | "spill"


class OverlayReportModel(BaseModel):
    path: str
    pages: int
    blocks_translated: int
    overflow_blocks: int
    untranslated_left: int


@router.post("/export-overlay", response_model=OverlayReportModel)
async def export_overlay_pdf(data: OverlayRequest) -> OverlayReportModel:
    from hnt.overlay.service import OverlayError, export_overlay

    try:
        project = get_project_manager().require_current()
    except NoProjectOpenError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No project open") from exc
    target = Path(data.path)
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        report = export_overlay(
            project.sessionmaker,
            source_pdf=Path(data.source_pdf),
            out=target,
            mode=data.mode,
        )
    except OverlayError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    return OverlayReportModel(**vars(report))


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


class ProjectSettingsModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    translation_mode: str
    style_params: dict[str, float]
    default_provider_id: int | None
    default_model: str | None


class ProjectSettingsUpdate(BaseModel):
    translation_mode: str | None = None
    style_params: dict[str, float] | None = None
    default_provider_id: int | None = None
    default_model: str | None = None


@router.get("/settings", response_model=ProjectSettingsModel)
async def project_settings() -> ProjectSettingsModel:
    try:
        project = get_project_manager().require_current()
    except NoProjectOpenError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No project open") from exc
    return ProjectSettingsModel.model_validate(get_settings(project.sessionmaker))


@router.put("/settings", response_model=ProjectSettingsModel)
async def update_project_settings(data: ProjectSettingsUpdate) -> ProjectSettingsModel:
    try:
        project = get_project_manager().require_current()
    except NoProjectOpenError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No project open") from exc
    updated = update_settings(
        project.sessionmaker,
        translation_mode=data.translation_mode,
        style_params=dict(data.style_params) if data.style_params is not None else None,
        default_provider_id=data.default_provider_id,
        default_model=data.default_model,
    )
    return ProjectSettingsModel.model_validate(updated)


class BackupEntry(BaseModel):
    path: str
    name: str


@router.get("/backups", response_model=list[BackupEntry])
async def list_backups() -> list[BackupEntry]:
    try:
        project = get_project_manager().require_current()
    except NoProjectOpenError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No project open") from exc
    # Newest first for display.
    return [
        BackupEntry(path=str(p), name=p.name)
        for p in reversed(backup.list_backups(project.path))
    ]


class RestoreRequest(BaseModel):
    path: str


@router.post("/restore", response_model=ProjectInfo)
async def restore_backup(data: RestoreRequest) -> ProjectInfo:
    manager = get_project_manager()
    try:
        project = manager.require_current()
    except NoProjectOpenError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No project open") from exc
    project_path = project.path
    manager.close()  # release file handles before overwriting
    try:
        ok = backup.restore_from(project_path, Path(data.path))
    except backup.BackupNotFoundError as exc:
        manager.open(str(project_path))
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Backup not found") from exc
    if not ok:
        manager.open(str(project_path))
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "Восстановленный файл повреждён"
        )
    return manager.open(str(project_path))
