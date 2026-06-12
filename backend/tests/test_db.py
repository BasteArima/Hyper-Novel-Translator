"""Tests for the database foundation: project DB round-trip and app migration."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import inspect

import hnt.db.migrate as migrate_mod
from hnt.db.engine import (
    create_project_db,
    make_engine,
    project_schema_version,
    project_sessionmaker,
)
from hnt.db.project_models import (
    PROJECT_SCHEMA_VERSION,
    Chapter,
    Project,
    Segment,
    Translation,
    Version,
)


def test_project_db_roundtrip(tmp_path: Path) -> None:
    engine = create_project_db(tmp_path / "book.hnt")
    assert project_schema_version(engine) == PROJECT_SCHEMA_VERSION

    sessionmaker = project_sessionmaker(engine)
    with sessionmaker.begin() as session:
        project = Project(title="The Book", source_lang="en", target_lang="ru")
        chapter = Chapter(position=0, title="Chapter 1")
        segment = Segment(position=0, source_text="Hello, world.")
        translation = Translation(content="Привет, мир.", provider="claude", model="x")
        translation.versions.append(Version(version_no=1, content="Привет, мир."))
        segment.translations.append(translation)
        chapter.segments.append(segment)
        project.chapters.append(chapter)
        session.add(project)

    with sessionmaker() as session:
        loaded = session.query(Project).one()
        version = loaded.chapters[0].segments[0].translations[0].versions[0]
        assert version.content == "Привет, мир."
        assert loaded.source_lang == "en"


def test_app_migration(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_path = tmp_path / "app.db"
    monkeypatch.setattr(migrate_mod, "app_db_path", lambda: db_path)

    migrate_mod.migrate_app_db()

    tables = set(inspect(make_engine(db_path)).get_table_names())
    assert {"provider_config", "setting", "recent_project", "alembic_version"} <= tables
