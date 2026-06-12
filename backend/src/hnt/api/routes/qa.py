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
from hnt.qa import reports
from hnt.qa.ai_review_manager import JobNotFoundError, get_ai_qa_manager
from hnt.qa.consistency import check_consistency
from hnt.qa.reports import NotFoundError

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
    report_id: int | None = None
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


# --------------------------------------------------------------------------
# 4.3 — Saved QA reports
# --------------------------------------------------------------------------
class ReportSummaryModel(BaseModel):
    id: int
    kind: str
    scope: str
    target_id: int | None
    provider: str | None
    model: str | None
    issues_total: int
    open_count: int
    created_at: str


class SavedIssueModel(BaseModel):
    id: int
    report_id: int
    severity: str
    category: str
    message: str
    segment_id: int | None
    chapter_id: int | None
    segment_position: int | None
    chapter_title: str | None
    source_excerpt: str
    target_excerpt: str
    status: str


class IssueStatusUpdate(BaseModel):
    status: str


@router.get("/reports", response_model=list[ReportSummaryModel])
async def list_reports() -> list[ReportSummaryModel]:
    return [ReportSummaryModel(**vars(r)) for r in reports.list_reports(_project().sessionmaker)]


@router.get("/reports/{report_id}/issues", response_model=list[SavedIssueModel])
async def report_issues(report_id: int) -> list[SavedIssueModel]:
    try:
        rows = reports.get_report_issues(_project().sessionmaker, report_id)
    except NotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Report not found") from exc
    return [SavedIssueModel(**vars(i)) for i in rows]


@router.put("/reports/issues/{issue_id}", response_model=SavedIssueModel)
async def update_issue(issue_id: int, data: IssueStatusUpdate) -> SavedIssueModel:
    try:
        view = reports.set_issue_status(_project().sessionmaker, issue_id, data.status)
    except NotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Issue not found") from exc
    return SavedIssueModel(**vars(view))


@router.delete("/reports/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_report(report_id: int) -> None:
    try:
        reports.delete_report(_project().sessionmaker, report_id)
    except NotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Report not found") from exc
