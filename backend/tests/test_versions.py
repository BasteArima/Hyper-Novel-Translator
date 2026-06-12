"""Tests for translation version history and rollback (Stage 6.1)."""

from __future__ import annotations

from pathlib import Path

import pytest

from hnt.content.service import save_translation
from hnt.content.versions import VersionNotFoundError, list_versions, restore_version
from hnt.db.engine import create_project_db, project_sessionmaker
from hnt.db.project_models import Chapter, Project, Segment


def _project(path: Path):  # type: ignore[no-untyped-def]
    maker = project_sessionmaker(create_project_db(path))
    with maker.begin() as session:
        project = Project(title="B", source_lang="en", target_lang="ru")
        chapter = Chapter(position=0)
        chapter.segments = [Segment(position=0, source_text="Hello.")]
        project.chapters = [chapter]
        session.add(project)
        session.flush()
        seg_id = chapter.segments[0].id
    return maker, seg_id


def test_versions_accumulate_and_restore(tmp_path: Path) -> None:
    maker, seg_id = _project(tmp_path / "b.hnt")

    save_translation(maker, seg_id, "Привет.")  # v-base, no prior content snapshot
    save_translation(maker, seg_id, "Здравствуй.")  # snapshots "Привет." as version 1
    save_translation(maker, seg_id, "Приветствую.")  # snapshots "Здравствуй." as version 2

    versions = list_versions(maker, seg_id)
    assert [v.version_no for v in versions] == [2, 1]  # newest first
    assert versions[0].content == "Здравствуй."
    assert versions[1].content == "Привет."

    # Roll back to version 1 ("Привет."); the present text is snapshotted first.
    view = restore_version(maker, seg_id, 1)
    assert view.translation == "Привет."
    # "Приветствую." is now also in history.
    contents = {v.content for v in list_versions(maker, seg_id)}
    assert "Приветствую." in contents


def test_restore_unknown_version_raises(tmp_path: Path) -> None:
    maker, seg_id = _project(tmp_path / "b.hnt")
    save_translation(maker, seg_id, "Привет.")
    with pytest.raises(VersionNotFoundError):
        restore_version(maker, seg_id, 99)


def test_list_versions_empty_when_no_translation(tmp_path: Path) -> None:
    maker, seg_id = _project(tmp_path / "b.hnt")
    assert list_versions(maker, seg_id) == []
