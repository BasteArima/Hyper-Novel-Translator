"""Tests for project lifecycle and recent-project tracking."""

from __future__ import annotations

from pathlib import Path

import pytest

from hnt.projects import recent
from hnt.projects.manager import (
    ProjectExistsError,
    ProjectManager,
    ProjectNotFoundError,
)
from hnt.projects.schemas import ProjectCreate


def _make(path: Path, title: str = "Book") -> ProjectCreate:
    return ProjectCreate(path=str(path), title=title, source_lang="en", target_lang="ru")


def test_create_open_close_and_recent(tmp_path: Path, app_db: Path) -> None:
    manager = ProjectManager()
    target = tmp_path / "mybook.hnt"

    info = manager.create(_make(target))
    assert info.title == "Book"
    assert info.path.endswith("mybook.hnt")
    assert manager.current is not None

    manager.close()
    assert manager.current is None

    reopened = manager.open(str(target))
    assert reopened.source_lang == "en"
    assert reopened.target_lang == "ru"

    paths = [r.path for r in recent.list_recent()]
    assert str(target) in paths


def test_suffix_is_coerced(tmp_path: Path, app_db: Path) -> None:
    manager = ProjectManager()
    info = manager.create(_make(tmp_path / "noext"))
    assert info.path.endswith(".hnt")


def test_create_existing_raises(tmp_path: Path, app_db: Path) -> None:
    manager = ProjectManager()
    target = tmp_path / "dup.hnt"
    manager.create(_make(target))
    with pytest.raises(ProjectExistsError):
        manager.create(_make(target))


def test_open_missing_raises(tmp_path: Path, app_db: Path) -> None:
    manager = ProjectManager()
    with pytest.raises(ProjectNotFoundError):
        manager.open(str(tmp_path / "ghost.hnt"))
