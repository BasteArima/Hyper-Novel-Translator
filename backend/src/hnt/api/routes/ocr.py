"""OCR endpoints (Stage 5.6): engine list + background OCR-import job with SSE."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from dataclasses import asdict
from pathlib import Path

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from hnt.ocr.base import OcrError
from hnt.ocr.manager import JobNotFoundError, get_ocr_manager
from hnt.ocr.service import available_engines
from hnt.projects.manager import NoProjectOpenError, get_project_manager

router = APIRouter(prefix="/ocr", tags=["ocr"])


class EngineModel(BaseModel):
    name: str
    available: bool


class OcrStartRequest(BaseModel):
    path: str
    engine: str | None = None


class OcrStatusModel(BaseModel):
    status: str
    done: int
    total: int
    chapters: int = 0
    segments: int = 0
    error: str | None = None


@router.get("/engines", response_model=list[EngineModel])
async def list_engines() -> list[EngineModel]:
    return [EngineModel(name=e.name, available=e.available) for e in available_engines()]


@router.post("/import", status_code=status.HTTP_201_CREATED)
async def start_ocr(data: OcrStartRequest) -> dict[str, int]:
    try:
        get_project_manager().require_current()
    except NoProjectOpenError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No project open") from exc
    if not Path(data.path).exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"File not found: {data.path}")
    try:
        job_id = await get_ocr_manager().start(path=data.path, engine_name=data.engine)
    except OcrError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
    return {"job_id": job_id}


@router.get("/import/{job_id}", response_model=OcrStatusModel)
async def ocr_status(job_id: int) -> OcrStatusModel:
    try:
        return OcrStatusModel(**asdict(get_ocr_manager().status(job_id)))
    except JobNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found") from exc


@router.post("/import/{job_id}/cancel")
async def cancel_ocr(job_id: int) -> dict[str, bool]:
    return {"cancelled": get_ocr_manager().cancel(job_id)}


@router.get("/import/{job_id}/events")
async def ocr_events(job_id: int) -> StreamingResponse:
    manager = get_ocr_manager()
    try:
        manager.status(job_id)
    except JobNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found") from exc

    async def stream() -> AsyncIterator[str]:
        async for update in manager.events(job_id):
            yield f"data: {json.dumps(asdict(update))}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream")
