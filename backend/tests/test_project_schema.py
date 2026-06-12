"""Tests for the expanded project schema and forward migration."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import text

from hnt.db.engine import create_project_db, project_schema_version, project_sessionmaker
from hnt.db.project_migrate import (
    PROJECT_SCHEMA_VERSION,
    ProjectSchemaTooNewError,
    migrate_project_db,
)
from hnt.db.project_models import (
    RunScope,
    RunStatus,
    TMKind,
    TranslationMemory,
    TranslationRun,
)


def test_new_tables_roundtrip(tmp_path: Path) -> None:
    engine = create_project_db(tmp_path / "b.hnt")
    maker = project_sessionmaker(engine)
    with maker.begin() as session:
        session.add(TranslationMemory(source="Harry", target="Гарри", kind=TMKind.NAME.value))
        session.add(
            TranslationRun(
                scope=RunScope.BOOK.value, status=RunStatus.QUEUED.value, segments_total=10
            )
        )
    with maker() as session:
        assert session.query(TranslationMemory).one().target == "Гарри"
        assert session.query(TranslationRun).one().segments_total == 10


def test_migrate_bumps_version(tmp_path: Path) -> None:
    engine = create_project_db(tmp_path / "b.hnt")
    with engine.begin() as conn:
        conn.execute(text("PRAGMA user_version = 1"))

    assert migrate_project_db(engine) == PROJECT_SCHEMA_VERSION
    assert project_schema_version(engine) == PROJECT_SCHEMA_VERSION
    # Idempotent: running again is a no-op.
    assert migrate_project_db(engine) == PROJECT_SCHEMA_VERSION


def test_migrate_rejects_newer_schema(tmp_path: Path) -> None:
    engine = create_project_db(tmp_path / "b.hnt")
    with engine.begin() as conn:
        conn.execute(text("PRAGMA user_version = 999"))
    with pytest.raises(ProjectSchemaTooNewError):
        migrate_project_db(engine)
