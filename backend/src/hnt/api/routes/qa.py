"""Quality-assurance endpoints (Stage 4). 4.1: offline consistency check."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from hnt.projects.manager import NoProjectOpenError, OpenProject, get_project_manager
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
