"""Tests for QA report persistence and migration to schema v6 (Stage 4.3)."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import inspect, text

from hnt.db.engine import create_project_db, project_sessionmaker
from hnt.db.project_migrate import migrate_project_db
from hnt.qa import reports
from hnt.qa.ai_review import AiQaIssue
from hnt.qa.reports import IssueInput, NotFoundError


def _issue(severity: str = "high", sid: int = 1) -> IssueInput:
    return IssueInput(
        severity=severity,
        category="meaning",
        message="Смысл искажён.",
        segment_id=sid,
        chapter_id=1,
        segment_position=0,
        chapter_title="One",
        source_excerpt="src",
        target_excerpt="tgt",
    )


def test_migration_adds_qa_tables(tmp_path: Path) -> None:
    engine = create_project_db(tmp_path / "b.hnt")
    with engine.begin() as conn:
        conn.execute(text("PRAGMA user_version = 5"))
    migrate_project_db(engine)
    tables = set(inspect(engine).get_table_names())
    assert {"qa_report", "qa_issue"} <= tables


def test_save_list_and_get(tmp_path: Path) -> None:
    maker = project_sessionmaker(create_project_db(tmp_path / "b.hnt"))
    report_id = reports.save_report(
        maker,
        kind="ai",
        scope="book",
        target_id=None,
        provider="openai",
        model="m",
        issues=[_issue("high", 1), _issue("low", 2)],
    )
    summaries = reports.list_reports(maker)
    assert len(summaries) == 1
    assert summaries[0].id == report_id
    assert summaries[0].issues_total == 2
    assert summaries[0].open_count == 2

    issues = reports.get_report_issues(maker, report_id)
    assert {i.severity for i in issues} == {"high", "low"}
    assert all(i.status == "open" for i in issues)


def test_set_status_updates_open_count(tmp_path: Path) -> None:
    maker = project_sessionmaker(create_project_db(tmp_path / "b.hnt"))
    rid = reports.save_report(
        maker,
        kind="ai",
        scope="book",
        target_id=None,
        provider="openai",
        model="m",
        issues=[_issue(), _issue()],
    )
    issues = reports.get_report_issues(maker, rid)
    reports.set_issue_status(maker, issues[0].id, "fixed")
    assert reports.list_reports(maker)[0].open_count == 1


def test_delete_report(tmp_path: Path) -> None:
    maker = project_sessionmaker(create_project_db(tmp_path / "b.hnt"))
    rid = reports.save_report(
        maker, kind="ai", scope="book", target_id=None, provider=None, model=None, issues=[_issue()]
    )
    reports.delete_report(maker, rid)
    assert reports.list_reports(maker) == []
    with pytest.raises(NotFoundError):
        reports.get_report_issues(maker, rid)


def test_from_ai_issue_maps_fields() -> None:
    ai = AiQaIssue(
        segment_id=9,
        chapter_id=2,
        chapter_title="C",
        segment_position=3,
        severity="medium",
        category="pronoun",
        comment="Неверное местоимение.",
        source_excerpt="s",
        target_excerpt="t",
    )
    inp = reports.from_ai_issue(ai)
    assert inp.message == "Неверное местоимение."
    assert inp.category == "pronoun"
    assert inp.segment_id == 9
