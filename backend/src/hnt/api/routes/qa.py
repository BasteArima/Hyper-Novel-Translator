"""Quality-assurance endpoints (Stage 4).

4.1: offline consistency check. 4.2: LLM-based AI-QA review (background job + SSE).
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from dataclasses import asdict

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from hnt.projects.manager import NoProjectOpenError, OpenProject, get_project_manager
from hnt.qa.ai_review_manager import JobNotFoundError, get_ai_qa_manager
from hnt.qa.consistency import check_consistency

router = APIRouter(prefix="/qa", tags=["qa"])


def _project() -> OpenProject:
    try:
        return get_project_manager().require_current()
    except NoProjectOpenError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No project open") from exc


class ConsistencyIssueModel(BaseModel):
    kind: str
    severity: str
    chapter_id: int
    chapter_title: str | None
    segment_id: int
    segment_position: int
    message: str
    term: str | None
    source_excerpt: str
    target_excerpt: str


class ConsistencyReportModel(BaseModel):
    issues: list[ConsistencyIssueModel]
    segments_checked: int
    counts: dict[str, int]


@router.post("/consistency", response_model=ConsistencyReportModel)
async def run_consistency() -> ConsistencyReportModel:
    report = check_consistency(_project().sessionmaker)
    return ConsistencyReportModel(
        issues=[ConsistencyIssueModel(**vars(i)) for i in report.issues],
        segments_checked=report.segments_checked,
        counts=report.counts,
    )


# --------------------------------------------------------------------------
# 4.2 — AI-QA review (LLM, background job)
# --------------------------------------------------------------------------
class AiQaRequest(BaseModel):
    provider_id: int
    model: str
    scope: str = "book"  # "book" | "chapter"
    target_id: int | None = None


class AiQaStatus(BaseModel):
    status: str
    done: int
    total: int
    issues_found: int
    error: str | None = None


class AiQaIssueModel(BaseModel):
    segment_id: int
    chapter_id: int
    chapter_title: str | None
    segment_position: int
    severity: str
    category: str
    comment: str
    source_excerpt: str
    target_excerpt: str


@router.post("/review", status_code=status.HTTP_201_CREATED)
async def start_review(data: AiQaRequest) -> dict[str, int]:
    _project()  # ensure a project is open
    job_id = await get_ai_qa_manager().start(
        provider_id=data.provider_id,
        model=data.model,
        scope=data.scope,
        target_id=data.target_id,
    )
    return {"job_id": job_id}


@router.get("/review/{job_id}", response_model=AiQaStatus)
async def review_status(job_id: int) -> AiQaStatus:
    try:
        return AiQaStatus(**asdict(get_ai_qa_manager().status(job_id)))
    except JobNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found") from exc


@router.post("/review/{job_id}/cancel")
async def cancel_review(job_id: int) -> dict[str, bool]:
    return {"cancelled": get_ai_qa_manager().cancel(job_id)}


@router.get("/review/{job_id}/result", response_model=list[AiQaIssueModel])
async def review_result(job_id: int) -> list[AiQaIssueModel]:
    try:
        issues = get_ai_qa_manager().result(job_id)
    except JobNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found") from exc
    return [AiQaIssueModel(**vars(i)) for i in issues]


@router.get("/review/{job_id}/events")
async def review_events(job_id: int) -> StreamingResponse:
    manager = get_ai_qa_manager()
    try:
        manager.status(job_id)
    except JobNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found") from exc

    async def stream() -> AsyncIterator[str]:
        async for update in manager.events(job_id):
            yield f"data: {json.dumps(asdict(update))}\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream")
