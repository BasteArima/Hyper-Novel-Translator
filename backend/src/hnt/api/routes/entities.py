"""Knowledge-entity endpoints: list/edit/approve/delete + LLM extraction job."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from dataclasses import asdict

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict

from hnt.knowledge import service
from hnt.knowledge.extraction_manager import JobNotFoundError, get_extraction_manager
from hnt.knowledge.service import NotFoundError
from hnt.projects.manager import NoProjectOpenError, OpenProject, get_project_manager

router = APIRouter(prefix="/entities", tags=["entities"])


def _project() -> OpenProject:
    try:
        return get_project_manager().require_current()
    except NoProjectOpenError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No project open") from exc


class EntityModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    entity_type: str
    name: str
    aliases: list[str]
    description: str | None
    proposed_target: str
    frequency: int
    approved: bool


class EntityUpdate(BaseModel):
    entity_type: str | None = None
    proposed_target: str | None = None


class ExtractRequest(BaseModel):
    provider_id: int
    model: str
    max_candidates: int = 150


class ExtractStatus(BaseModel):
    status: str
    done: int
    total: int
    written: int
    error: str | None = None


@router.get("", response_model=list[EntityModel])
async def list_entities() -> list[EntityModel]:
    return [EntityModel.model_validate(e) for e in service.list_entities(_project().sessionmaker)]


@router.put("/{entity_id}", response_model=EntityModel)
async def update_entity(entity_id: int, data: EntityUpdate) -> EntityModel:
    try:
        view = service.update_entity(
            _project().sessionmaker,
            entity_id,
            entity_type=data.entity_type,
            proposed_target=data.proposed_target,
        )
    except NotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Entity not found") from exc
    return EntityModel.model_validate(view)


@router.post("/{entity_id}/approve", response_model=EntityModel)
async def approve_entity(entity_id: int) -> EntityModel:
    try:
        view = service.approve_entity(_project().sessionmaker, entity_id)
    except NotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Entity not found") from exc
    return EntityModel.model_validate(view)


@router.delete("/{entity_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_entity(entity_id: int) -> None:
    try:
        service.delete_entity(_project().sessionmaker, entity_id)
    except NotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Entity not found") from exc


# --- Extraction job ---
@router.post("/extract", status_code=status.HTTP_201_CREATED)
async def start_extract(data: ExtractRequest) -> dict[str, int]:
    _project()  # ensure a project is open
    job_id = await get_extraction_manager().start(
        provider_id=data.provider_id, model=data.model, max_candidates=data.max_candidates
    )
    return {"job_id": job_id}


@router.get("/extract/{job_id}", response_model=ExtractStatus)
async def extract_status(job_id: int) -> ExtractStatus:
    try:
        return ExtractStatus(**asdict(get_extraction_manager().status(job_id)))
    except JobNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found") from exc


@router.post("/extract/{job_id}/cancel")
async def cancel_extract(job_id: int) -> dict[str, bool]:
    return {"cancelled": get_extraction_manager().cancel(job_id)}


@router.get("/extract/{job_id}/events")
async def extract_events(job_id: int) -> StreamingResponse:
    manager = get_extraction_manager()
    try:
        manager.status(job_id)
    except JobNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found") from exc

    async def stream() -> AsyncIterator[str]:
        async for update in manager.events(job_id):
            yield f"data: {json.dumps(asdict(update))}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream")
