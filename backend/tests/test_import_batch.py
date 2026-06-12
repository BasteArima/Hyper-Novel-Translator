"""Tests for batch import (Stage 5.7)."""

from __future__ import annotations

from pathlib import Path

from hnt.db.engine import create_project_db, project_sessionmaker
from hnt.db.project_models import Chapter, Project
from hnt.importing.service import import_paths


def _project(path: Path):  # type: ignore[no-untyped-def]
    maker = project_sessionmaker(create_project_db(path))
    with maker.begin() as session:
        session.add(Project(title="B", source_lang="en", target_lang="ru"))
    return maker


def test_import_paths_imports_each_and_isolates_errors(tmp_path: Path) -> None:
    maker = _project(tmp_path / "b.hnt")

    good1 = tmp_path / "a.txt"
    good1.write_text("Глава 1\n\nПервый абзац.\n\nВторой абзац.", encoding="utf-8")
    good2 = tmp_path / "b.md"
    good2.write_text("# Глава 2\n\nТекст главы два.", encoding="utf-8")
    bad = tmp_path / "c.xyz"
    bad.write_text("unsupported", encoding="utf-8")

    results = import_paths([good1, good2, bad], maker)
    assert [r.ok for r in results] == [True, True, False]
    assert results[0].chapters >= 1
    assert results[2].error is not None

    # Both good files landed as chapters in the same project.
    with maker() as session:
        assert session.query(Chapter).count() >= 2
