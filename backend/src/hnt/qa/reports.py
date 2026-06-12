"""Persist and manage QA reports/issues in the project DB (Stage 4.3)."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import func
from sqlalchemy.orm import Session, sessionmaker

from hnt.db.project_models import QAIssue, QAIssueStatus, QAReport
from hnt.qa.ai_review import AiQaIssue


class NotFoundError(Exception):
    """No report/issue with the given id in the open project."""


@dataclass(frozen=True)
class IssueInput:
    severity: str
    category: str
    message: str
    segment_id: int | None
    chapter_id: int | None
    segment_position: int | None
    chapter_title: str | None
    source_excerpt: str
    target_excerpt: str


@dataclass(frozen=True)
class ReportSummaryView:
    id: int
    kind: str
    scope: str
    target_id: int | None
    provider: str | None
    model: str | None
    issues_total: int
    open_count: int
    created_at: str


@dataclass(frozen=True)
class IssueView:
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


def from_ai_issue(issue: AiQaIssue) -> IssueInput:
    return IssueInput(
        severity=issue.severity,
        category=issue.category,
        message=issue.comment,
        segment_id=issue.segment_id,
        chapter_id=issue.chapter_id,
        segment_position=issue.segment_position,
        chapter_title=issue.chapter_title,
        source_excerpt=issue.source_excerpt,
        target_excerpt=issue.target_excerpt,
    )


def _issue_view(row: QAIssue) -> IssueView:
    return IssueView(
        id=row.id,
        report_id=row.report_id,
        severity=row.severity,
        category=row.category,
        message=row.message,
        segment_id=row.segment_id,
        chapter_id=row.chapter_id,
        segment_position=row.segment_position,
        chapter_title=row.chapter_title,
        source_excerpt=row.source_excerpt,
        target_excerpt=row.target_excerpt,
        status=row.status,
    )


def save_report(
    maker: sessionmaker[Session],
    *,
    kind: str,
    scope: str,
    target_id: int | None,
    provider: str | None,
    model: str | None,
    issues: list[IssueInput],
) -> int:
    """Persist a report and its issues; returns the new report id."""
    with maker.begin() as session:
        report = QAReport(
            kind=kind,
            scope=scope,
            target_id=target_id,
            provider=provider,
            model=model,
            issues_total=len(issues),
        )
        session.add(report)
        session.flush()
        for i in issues:
            session.add(
                QAIssue(
                    report_id=report.id,
                    severity=i.severity,
                    category=i.category,
                    message=i.message,
                    segment_id=i.segment_id,
                    chapter_id=i.chapter_id,
                    segment_position=i.segment_position,
                    chapter_title=i.chapter_title,
                    source_excerpt=i.source_excerpt,
                    target_excerpt=i.target_excerpt,
                )
            )
        session.flush()
        return report.id


def list_reports(maker: sessionmaker[Session]) -> list[ReportSummaryView]:
    with maker() as session:
        count_rows = (
            session.query(QAIssue.report_id, func.count(QAIssue.id))
            .filter(QAIssue.status == QAIssueStatus.OPEN.value)
            .group_by(QAIssue.report_id)
            .all()
        )
        open_counts: dict[int, int] = {row[0]: row[1] for row in count_rows}
        rows = session.query(QAReport).order_by(QAReport.id.desc()).all()
        return [
            ReportSummaryView(
                id=r.id,
                kind=r.kind,
                scope=r.scope,
                target_id=r.target_id,
                provider=r.provider,
                model=r.model,
                issues_total=r.issues_total,
                open_count=open_counts.get(r.id, 0),
                created_at=r.created_at.isoformat(),
            )
            for r in rows
        ]


def get_report_issues(maker: sessionmaker[Session], report_id: int) -> list[IssueView]:
    with maker() as session:
        if session.get(QAReport, report_id) is None:
            raise NotFoundError(str(report_id))
        rows = session.query(QAIssue).filter(QAIssue.report_id == report_id).order_by(QAIssue.id)
        return [_issue_view(r) for r in rows]


def set_issue_status(maker: sessionmaker[Session], issue_id: int, status: str) -> IssueView:
    with maker.begin() as session:
        row = session.get(QAIssue, issue_id)
        if row is None:
            raise NotFoundError(str(issue_id))
        row.status = status
        session.flush()
        return _issue_view(row)


def delete_report(maker: sessionmaker[Session], report_id: int) -> None:
    with maker.begin() as session:
        row = session.get(QAReport, report_id)
        if row is None:
            raise NotFoundError(str(report_id))
        session.delete(row)
