"""Translation run endpoints: start, stream progress (SSE), cancel, status."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from dataclasses import asdict

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from hnt.projects.manager import NoProjectOpenError
from hnt.providers.service import ProviderNotFoundError
from hnt.translation.run_manager import RunNotFoundError, get_run_manager

router = APIRouter(prefix="/translation", tags=["translation"])


class StartRunRequest(BaseModel):
    scope: str = "chapter"  # "book" | "chapter" | "segment"
    target_id: int | None = None
    provider_id: int
    model: str
    # Optional backup provider/model used automatically if the primary fails.
    fallback_provider_id: int | None = None
    fallback_model: str | None = None


class StartRunResponse(BaseModel):
    run_id: int


class RunStatusResponse(BaseModel):
    status: str
    segments_total: int
    segments_done: int
    prompt_tokens: int
    completion_tokens: int
    cost: float
    current_chapter_id: int | None = None
    error: str | None = None


@router.post("/runs", response_model=StartRunResponse, status_code=status.HTTP_201_CREATED)
async def start_run(data: StartRunRequest) -> StartRunResponse:
    if data.scope not in {"book", "chapter", "segment"}:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Invalid scope")
    try:
        run_id = await get_run_manager().start(
            scope=data.scope,
            target_id=data.target_id,
            provider_id=data.provider_id,
            model=data.model,
            fallback_provider_id=data.fallback_provider_id,
            fallback_model=data.fallback_model,
        )
    except NoProjectOpenError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No project open") from exc
    except ProviderNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Provider not found") from exc
    return StartRunResponse(run_id=run_id)


@router.get("/runs/{run_id}", response_model=RunStatusResponse)
async def run_status(run_id: int) -> RunStatusResponse:
    try:
        update = get_run_manager().status(run_id)
    except RunNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Run not found") from exc
    return RunStatusResponse(**asdict(update))


@router.post("/runs/{run_id}/cancel")
async def cancel_run(run_id: int) -> dict[str, bool]:
    return {"cancelled": get_run_manager().cancel(run_id)}


@router.get("/chapters/{chapter_id}/active-run")
async def active_run(chapter_id: int) -> dict[str, int | None]:
    return {"run_id": get_run_manager().active_run_for_chapter(chapter_id)}


@router.get("/runs/{run_id}/events")
async def run_events(run_id: int) -> StreamingResponse:
    manager = get_run_manager()
    try:
        manager.status(run_id)  # validate existence before streaming
    except RunNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Run not found") from exc

    async def event_stream() -> AsyncIterator[str]:
        async for update in manager.events(run_id):
            yield f"data: {json.dumps(asdict(update))}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")
