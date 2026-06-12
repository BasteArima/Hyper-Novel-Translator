"""Unit test for RunManager.active_run_for_chapter (chapter/book matching)."""

from __future__ import annotations

from typing import Any, cast

from hnt.translation.run_manager import RunManager, _queued, _RunState


def _state(run_id: int, scope: str, target_id: int | None) -> _RunState:
    return _RunState(
        run_id=run_id,
        maker=cast(Any, None),
        scope=scope,
        target_id=target_id,
        latest=_queued(),
    )


def test_active_run_for_chapter_matches_chapter_and_book() -> None:
    manager = RunManager()
    chapter_run = _state(5, "chapter", 7)
    manager._runs[5] = chapter_run

    assert manager.active_run_for_chapter(7) == 5
    assert manager.active_run_for_chapter(8) is None  # different chapter

    chapter_run.finished.set()
    assert manager.active_run_for_chapter(7) is None  # finished is ignored

    manager._runs[6] = _state(6, "book", None)
    assert manager.active_run_for_chapter(999) == 6  # a book run covers any chapter
