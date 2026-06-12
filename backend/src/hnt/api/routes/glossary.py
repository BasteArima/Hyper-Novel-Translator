"""Glossary endpoints: CRUD, import/export (CSV/JSON)."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, ConfigDict

from hnt.db.project_models import EntityType
from hnt.knowledge import service
from hnt.knowledge.io import (
    UnsupportedGlossaryFormatError,
    export_glossary,
    import_glossary,
)
from hnt.knowledge.service import NotFoundError
from hnt.projects.manager import NoProjectOpenError, OpenProject, get_project_manager

router = APIRouter(prefix="/glossary", tags=["glossary"])


def _project() -> OpenProject:
    try:
        return get_project_manager().require_current()
    except NoProjectOpenError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No project open") from exc


class GlossaryEntryModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source: str
    target: str
    keep_original: bool
    category: str
    note: str | None


class GlossaryCreate(BaseModel):
    source: str
    target: str = ""
    keep_original: bool = False
    category: str = EntityType.TERM.value
    note: str | None = None


class GlossaryUpdate(BaseModel):
    target: str | None = None
    keep_original: bool | None = None
    note: str | None = None


class PathRequest(BaseModel):
    path: str


@router.get("", response_model=list[GlossaryEntryModel])
async def list_entries() -> list[GlossaryEntryModel]:
    return [
        GlossaryEntryModel.model_validate(v) for v in service.list_glossary(_project().sessionmaker)
    ]


@router.post("", response_model=GlossaryEntryModel, status_code=status.HTTP_201_CREATED)
async def create_entry(data: GlossaryCreate) -> GlossaryEntryModel:
    view = service.add_glossary(
        _project().sessionmaker,
        source=data.source,
        target=data.target,
        keep_original=data.keep_original,
        category=data.category,
        note=data.note,
    )
    return GlossaryEntryModel.model_validate(view)


@router.put("/{entry_id}", response_model=GlossaryEntryModel)
async def update_entry(entry_id: int, data: GlossaryUpdate) -> GlossaryEntryModel:
    try:
        view = service.update_glossary(
            _project().sessionmaker,
            entry_id,
            target=data.target,
            keep_original=data.keep_original,
            note=data.note,
        )
    except NotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Entry not found") from exc
    return GlossaryEntryModel.model_validate(view)


@router.delete("/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_entry(entry_id: int) -> None:
    try:
        service.delete_glossary(_project().sessionmaker, entry_id)
    except NotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Entry not found") from exc


@router.post("/export")
async def export_entries(data: PathRequest) -> dict[str, int]:
    target = Path(data.path)
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        count = export_glossary(_project().sessionmaker, target)
    except UnsupportedGlossaryFormatError as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, f"Unsupported format: {exc}"
        ) from exc
    return {"count": count}


@router.post("/import")
async def import_entries(data: PathRequest) -> dict[str, int]:
    source = Path(data.path)
    if not source.exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"File not found: {source}")
    try:
        result = import_glossary(_project().sessionmaker, source)
    except UnsupportedGlossaryFormatError as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, f"Unsupported format: {exc}"
        ) from exc
    return {"added": result.added, "updated": result.updated}
