"""Tests for parsing, chunking, batch translation, and the run executor."""

from __future__ import annotations

import re
from collections.abc import AsyncIterator
from pathlib import Path

from sqlalchemy.orm import Session, sessionmaker

from hnt.db.engine import create_project_db, open_project_db, project_sessionmaker
from hnt.db.project_models import (
    Chapter,
    Project,
    RunScope,
    RunStatus,
    Segment,
    SegmentStatus,
    Translation,
    TranslationRun,
)
from hnt.providers.llm.base import (
    DEFAULT_MAX_TOKENS,
    CompletionResult,
    StreamEvent,
    Usage,
)
from hnt.translation.chunking import chunk_segments
from hnt.translation.context import BuildContext, SegmentInput
from hnt.translation.engine import translate_batch
from hnt.translation.parsing import parse_numbered
from hnt.translation.runner import RunConfig, RunUpdate, execute_run

_PAIR = re.compile(r"^\s*\[(\d+)\]\s?(.*)$", re.M)


class MockProvider:
    """Echoes numbered segments as `RU:<source>`; supports a numbering-fail mode."""

    def __init__(self, fail_numbering: bool = False) -> None:
        self.calls = 0
        self._fail = fail_numbering

    async def complete(
        self,
        *,
        system: str,
        user: str,
        model: str,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        temperature: float | None = None,
    ) -> CompletionResult:
        self.calls += 1
        pairs = _PAIR.findall(user)
        if not pairs:  # summary call (no numbered segments)
            return CompletionResult("Краткое резюме главы.", Usage(8, 4), model)
        if self._fail and len(pairs) > 1:
            return CompletionResult("no markers at all", Usage(10, 5), model)
        text = "\n".join(f"[{n}] RU:{t}" for n, t in pairs)
        return CompletionResult(text, Usage(10, 5), model)

    async def stream(
        self,
        *,
        system: str,
        user: str,
        model: str,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        temperature: float | None = None,
    ) -> AsyncIterator[StreamEvent]:
        raise NotImplementedError
        yield  # pragma: no cover


def test_parse_numbered_ok_and_fail() -> None:
    assert parse_numbered("[1] a\n[2] b", 2) == ["a", "b"]
    assert parse_numbered("[1] a\nmore", 1) == ["a\nmore"]
    assert parse_numbered("no markers", 2) is None
    assert parse_numbered("[1] a", 2) is None  # missing [2]


def test_chunk_segments_respects_budget() -> None:
    segs = [SegmentInput(i, "word " * 40) for i in range(5)]  # ~50 tokens each
    batches = chunk_segments(segs, max_tokens=120)
    assert sum(len(b) for b in batches) == 5
    assert all(len(b) <= 3 for b in batches)


async def test_translate_batch_aligns() -> None:
    provider = MockProvider()
    ctx = BuildContext(source_lang="en", target_lang="ru", mode="literary")
    segs = [SegmentInput(0, "Hello."), SegmentInput(1, "Bye.")]
    result = await translate_batch(provider, ctx, segs, model="m")
    assert result.translations == ["RU:Hello.", "RU:Bye."]
    assert provider.calls == 1


async def test_translate_batch_falls_back_per_segment() -> None:
    provider = MockProvider(fail_numbering=True)
    ctx = BuildContext(source_lang="en", target_lang="ru", mode="literary")
    segs = [SegmentInput(0, "Hello."), SegmentInput(1, "Bye.")]
    result = await translate_batch(provider, ctx, segs, model="m")
    assert result.translations == ["RU:Hello.", "RU:Bye."]
    assert provider.calls == 3  # 1 failed batch + 2 singles


def _make_project(path: Path) -> tuple[int, int]:
    """Create a project DB with one chapter (2 segments) and a queued run."""
    maker = project_sessionmaker(create_project_db(path))
    with maker.begin() as session:
        project = Project(title="B", source_lang="en", target_lang="ru")
        chapter = Chapter(position=0, title="Ch1")
        chapter.segments = [
            Segment(position=0, source_text="Hello."),
            Segment(position=1, source_text="The end."),
        ]
        project.chapters = [chapter]
        session.add(project)
        session.flush()
        run = TranslationRun(scope=RunScope.CHAPTER.value, status=RunStatus.QUEUED.value)
        session.add(run)
        session.flush()
        run_id, chapter_id = run.id, chapter.id
    return run_id, chapter_id


def _open(path: Path) -> sessionmaker[Session]:
    return project_sessionmaker(open_project_db(path))


async def test_execute_run_translates_chapter(tmp_path: Path) -> None:
    path = tmp_path / "b.hnt"
    run_id, chapter_id = _make_project(path)
    maker = _open(path)

    updates: list[RunUpdate] = []
    final = await execute_run(
        maker=maker,
        provider=MockProvider(),
        scope="chapter",
        target_id=chapter_id,
        config=RunConfig(model="claude-opus-4-8", generate_summaries=False),
        run_id=run_id,
        progress=updates.append,
        is_cancelled=lambda: False,
    )

    assert final.status == RunStatus.COMPLETED.value
    assert (final.segments_total, final.segments_done) == (2, 2)
    assert final.prompt_tokens > 0
    assert updates[-1].status == RunStatus.COMPLETED.value

    with maker() as session:
        translations = session.query(Translation).order_by(Translation.id).all()
        assert [t.content for t in translations] == ["RU:Hello.", "RU:The end."]
        statuses = {s.status for s in session.query(Segment).all()}
        assert statuses == {SegmentStatus.TRANSLATED.value}
        run = session.get(TranslationRun, run_id)
        assert run is not None and run.status == RunStatus.COMPLETED.value


async def test_execute_run_can_cancel(tmp_path: Path) -> None:
    path = tmp_path / "b.hnt"
    run_id, chapter_id = _make_project(path)
    maker = _open(path)
    final = await execute_run(
        maker=maker,
        provider=MockProvider(),
        scope="chapter",
        target_id=chapter_id,
        config=RunConfig(model="m", generate_summaries=False),
        run_id=run_id,
        progress=lambda _u: None,
        is_cancelled=lambda: True,  # cancel before any work
    )
    assert final.status == RunStatus.CANCELLED.value
    assert final.segments_done == 0


async def test_execute_run_generates_summary(tmp_path: Path) -> None:
    path = tmp_path / "b.hnt"
    run_id, chapter_id = _make_project(path)
    maker = _open(path)
    await execute_run(
        maker=maker,
        provider=MockProvider(),
        scope="chapter",
        target_id=chapter_id,
        config=RunConfig(model="claude-opus-4-8", generate_summaries=True),
        run_id=run_id,
        progress=lambda _u: None,
        is_cancelled=lambda: False,
    )
    with maker() as session:
        chapter = session.get(Chapter, chapter_id)
        assert chapter is not None and chapter.summary == "Краткое резюме главы."
