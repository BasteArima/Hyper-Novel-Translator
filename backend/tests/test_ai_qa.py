"""Tests for the AI-QA review core, parsing, and the background manager (Stage 4.2)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

import pytest

from hnt.db.engine import create_project_db, project_sessionmaker
from hnt.db.project_models import Chapter, Project, Segment, Translation
from hnt.providers.llm.base import DEFAULT_MAX_TOKENS, CompletionResult, StreamEvent, Usage
from hnt.qa.ai_review import load_pairs, parse_issue_lines, review_translations


class _Mock:
    """Flags pair #1 of every batch with a high-severity meaning issue."""

    async def complete(
        self,
        *,
        system: str,
        user: str,
        model: str,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        temperature: float | None = None,
    ) -> CompletionResult:
        return CompletionResult("1 | high | meaning | Смысл искажён.", Usage(10, 5), model)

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


def _project(path: Path, *, n: int = 3):  # type: ignore[no-untyped-def]
    maker = project_sessionmaker(create_project_db(path))
    with maker.begin() as session:
        project = Project(title="B", source_lang="en", target_lang="ru")
        chapter = Chapter(position=0, title="One")
        project.chapters = [chapter]
        session.add(project)
        session.flush()
        for i in range(n):
            seg = Segment(chapter_id=chapter.id, position=i, source_text=f"Source {i}.")
            session.add(seg)
            session.flush()
            session.add(Translation(segment_id=seg.id, content=f"Перевод {i}.", is_current=True))
    return maker


def test_parse_issue_lines_maps_to_segments() -> None:
    from hnt.qa.ai_review import QaPair

    batch = [
        QaPair(
            segment_id=11,
            chapter_id=1,
            chapter_title="C",
            segment_position=0,
            source="a",
            target="б",
        ),
        QaPair(
            segment_id=22,
            chapter_id=1,
            chapter_title="C",
            segment_position=1,
            source="c",
            target="д",
        ),
    ]
    text = "2 | low | pronoun | Неверное местоимение.\nbad line\n9 | high | x | out of range"
    issues = parse_issue_lines(text, batch)
    assert len(issues) == 1
    assert issues[0].segment_id == 22
    assert issues[0].severity == "low"
    assert issues[0].category == "pronoun"


def test_parse_issue_lines_defaults_bad_severity() -> None:
    from hnt.qa.ai_review import QaPair

    batch = [
        QaPair(
            segment_id=1,
            chapter_id=1,
            chapter_title=None,
            segment_position=0,
            source="a",
            target="б",
        )
    ]
    issues = parse_issue_lines("1 | screaming | meaning | Ошибка.", batch)
    assert issues[0].severity == "medium"


def test_load_pairs_skips_empty_translation(tmp_path: Path) -> None:
    maker = _project(tmp_path / "b.hnt", n=2)
    with maker.begin() as session:
        seg = Segment(chapter_id=1, position=5, source_text="No translation here.")
        session.add(seg)
    with maker() as session:
        pairs = load_pairs(session, scope="book", target_id=None)
    # only the 2 translated segments are returned, not the untranslated one
    assert len(pairs) == 2


async def test_review_translations_flags_first_of_each_batch(tmp_path: Path) -> None:
    maker = _project(tmp_path / "b.hnt", n=3)
    progress: list[tuple[int, int, int]] = []
    issues = await review_translations(
        maker=maker,
        provider=_Mock(),
        model="m",
        source_lang="en",
        target_lang="ru",
        scope="book",
        target_id=None,
        on_progress=lambda d, t, f: progress.append((d, t, f)),
        is_cancelled=lambda: False,
    )
    assert len(issues) == 1  # one batch (3 ≤ 12), pair #1 flagged
    assert issues[0].severity == "high"
    assert progress[-1][0] == progress[-1][1] == 3


async def test_ai_qa_manager_end_to_end(
    tmp_path: Path, app_db: Path, memory_keyring: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    import hnt.qa.ai_review_manager as qm
    from hnt.importing.segmentation import segment_plain_text
    from hnt.importing.service import import_book
    from hnt.projects.manager import get_project_manager
    from hnt.projects.schemas import ProjectCreate
    from hnt.providers import service as provider_service
    from hnt.providers.schemas import ProviderCreate
    from hnt.providers.types import ProviderType

    monkeypatch.setattr(qm, "build_provider", lambda *a, **k: _Mock())

    manager = get_project_manager()
    manager.create(
        ProjectCreate(
            path=str(tmp_path / "book.hnt"), title="B", source_lang="en", target_lang="ru"
        )
    )
    project = manager.require_current()
    import_book(segment_plain_text("Глава 1\n\nThe hero spoke.\n\nShe left."), project.sessionmaker)
    # give the segments translations so they are reviewable
    with project.sessionmaker.begin() as session:
        for seg in session.query(Segment).all():
            session.add(Translation(segment_id=seg.id, content="Перевод.", is_current=True))

    provider = provider_service.create_provider(
        ProviderCreate(provider_type=ProviderType.OPENAI, name="P", api_key="x")
    )
    try:
        job_id = await qm.get_ai_qa_manager().start(
            provider_id=provider.id, model="m", scope="book", target_id=None
        )
        final = await qm.get_ai_qa_manager().wait(job_id)
        assert final.status == "completed"
        assert final.issues_found >= 1
        result = qm.get_ai_qa_manager().result(job_id)
        assert result[0].severity == "high"
    finally:
        manager.close()
