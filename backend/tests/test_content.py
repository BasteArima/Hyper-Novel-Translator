"""Tests for editor reads/writes: chapter segments and manual edits."""

from __future__ import annotations

from pathlib import Path

import pytest

from hnt.content.service import (
    SegmentNotFoundError,
    chapter_segments,
    save_translation,
)
from hnt.db.engine import create_project_db, project_sessionmaker
from hnt.db.project_models import (
    Chapter,
    Project,
    SegmentStatus,
    Translation,
    Version,
)


def _project_with_segments(path: Path) -> int:
    maker = project_sessionmaker(create_project_db(path))
    with maker.begin() as session:
        project = Project(title="B", source_lang="en", target_lang="ru")
        chapter = Chapter(position=0)
        from hnt.db.project_models import Segment

        chapter.segments = [
            Segment(position=0, source_text="Hello."),
            Segment(position=1, source_text="Bye."),
        ]
        # one pre-existing translation on the first segment
        chapter.segments[0].translations = [Translation(content="Привет.", is_current=True)]
        project.chapters = [chapter]
        session.add(project)
        session.flush()
        return chapter.id


def test_chapter_segments_view(tmp_path: Path) -> None:
    path = tmp_path / "b.hnt"
    chapter_id = _project_with_segments(path)
    views = chapter_segments(_reopen(path), chapter_id)
    assert [v.translation for v in views] == ["Привет.", None]
    assert views[0].source_text == "Hello."


def test_save_translation_snapshots_version(tmp_path: Path) -> None:
    path = tmp_path / "b.hnt"
    chapter_id = _project_with_segments(path)
    maker = _reopen(path)
    seg_id = chapter_segments(maker, chapter_id)[0].id

    view = save_translation(maker, seg_id, "Здравствуйте.")
    assert view.translation == "Здравствуйте."
    assert view.status == SegmentStatus.EDITED.value

    with maker() as session:
        versions = session.query(Version).all()
        assert [v.content for v in versions] == ["Привет."]  # old text snapshotted
        current = session.query(Translation).filter_by(id=view.translation_id).one()
        assert current.content == "Здравствуйте."


def test_save_translation_missing_segment(tmp_path: Path) -> None:
    path = tmp_path / "b.hnt"
    _project_with_segments(path)
    maker = _reopen(path)
    with pytest.raises(SegmentNotFoundError):
        save_translation(maker, 9999, "x")


def _reopen(path: Path):  # type: ignore[no-untyped-def]
    from hnt.db.engine import open_project_db

    return project_sessionmaker(open_project_db(path))
