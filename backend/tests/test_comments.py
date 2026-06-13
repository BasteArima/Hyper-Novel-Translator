"""Tests for per-segment comments (Stage 6.3)."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import inspect, text

from hnt.content.comments import (
    CommentNotFoundError,
    add_comment,
    comment_counts,
    delete_comment,
    list_comments,
    update_comment,
)
from hnt.content.service import chapter_segments
from hnt.db.engine import create_project_db, project_sessionmaker
from hnt.db.project_migrate import migrate_project_db
from hnt.db.project_models import Chapter, Project, Segment


def _project(path: Path):  # type: ignore[no-untyped-def]
    maker = project_sessionmaker(create_project_db(path))
    with maker.begin() as session:
        project = Project(title="B", source_lang="en", target_lang="ru")
        chapter = Chapter(position=0)
        chapter.segments = [
            Segment(position=0, source_text="Hello."),
            Segment(position=1, source_text="Bye."),
        ]
        project.chapters = [chapter]
        session.add(project)
        session.flush()
        ids = (chapter.id, chapter.segments[0].id, chapter.segments[1].id)
    return maker, ids


def test_migration_adds_comment_table(tmp_path: Path) -> None:
    engine = create_project_db(tmp_path / "b.hnt")
    with engine.begin() as conn:
        conn.execute(text("PRAGMA user_version = 6"))
    migrate_project_db(engine)
    assert "comment" in set(inspect(engine).get_table_names())


def test_comment_crud_and_counts(tmp_path: Path) -> None:
    maker, (chapter_id, seg0, seg1) = _project(tmp_path / "b.hnt")

    c1 = add_comment(maker, seg0, "Проверить имя.")
    add_comment(maker, seg0, "И тон тоже.")
    assert len(list_comments(maker, seg0)) == 2

    updated = update_comment(maker, c1.id, resolved=True)
    assert updated.resolved is True

    assert comment_counts(maker, [seg0, seg1]) == {seg0: 2}

    # Surfaced as a badge count on the segment view.
    views = {v.id: v for v in chapter_segments(maker, chapter_id)}
    assert views[seg0].comment_count == 2
    assert views[seg1].comment_count == 0

    delete_comment(maker, c1.id)
    assert len(list_comments(maker, seg0)) == 1
    with pytest.raises(CommentNotFoundError):
        delete_comment(maker, c1.id)
