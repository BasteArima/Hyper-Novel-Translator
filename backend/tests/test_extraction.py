"""Tests for candidate detection, line parsing, and LLM entity extraction."""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

import pytest

from hnt.db.engine import create_project_db, project_sessionmaker
from hnt.db.project_models import Chapter, Project, Segment
from hnt.knowledge import service
from hnt.knowledge.candidates import extract_candidates
from hnt.knowledge.extraction import extract_entities, parse_entity_lines
from hnt.providers.llm.base import DEFAULT_MAX_TOKENS, CompletionResult, StreamEvent, Usage


class _Mock:
    async def complete(
        self,
        *,
        system: str,
        user: str,
        model: str,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        temperature: float | None = None,
    ) -> CompletionResult:
        lines = [f"{name} | character | RU:{name}" for name in user.splitlines() if name.strip()]
        return CompletionResult("\n".join(lines), Usage(10, 5), model)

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


def test_candidates_skip_sentence_starts_keep_names() -> None:
    text = "She met Mara. Then Mara and Mara left. They sailed the Black Sea today."
    cands = {c.text: c.frequency for c in extract_candidates(text, min_freq=2)}
    assert "Mara" in cands and cands["Mara"] >= 2
    assert "Black Sea" in cands  # multiword kept even at freq 1
    assert "She" not in cands and "Then" not in cands and "They" not in cands


def test_parse_entity_lines() -> None:
    text = "- Mara | character | Мара\nBlack Sea | place |\nnonsense line\n3) Acme|org|Акме"
    parsed = {p.name: (p.type, p.translation) for p in parse_entity_lines(text)}
    assert parsed["Mara"] == ("character", "Мара")
    assert parsed["Black Sea"] == ("place", "")
    assert parsed["Acme"] == ("org", "Акме")


def _project(path: Path):  # type: ignore[no-untyped-def]
    maker = project_sessionmaker(create_project_db(path))
    with maker.begin() as session:
        project = Project(title="B", source_lang="en", target_lang="ru")
        chapter = Chapter(position=0)
        chapter.segments = [
            Segment(position=0, source_text="The hero met Mara in the city."),
            Segment(position=1, source_text="Mara smiled at Mara again."),
            Segment(position=2, source_text="They sailed the Black Sea today."),
        ]
        project.chapters = [chapter]
        session.add(project)
    return maker


async def test_extract_entities_writes_rows(tmp_path: Path) -> None:
    maker = _project(tmp_path / "b.hnt")
    progress: list[tuple[int, int]] = []
    written = await extract_entities(
        maker=maker,
        provider=_Mock(),
        model="m",
        target_lang="ru",
        on_progress=lambda d, t: progress.append((d, t)),
        is_cancelled=lambda: False,
    )
    assert written == 2
    entities = {e.name: e for e in service.list_entities(maker)}
    assert set(entities) == {"Mara", "Black Sea"}
    assert entities["Mara"].proposed_target == "RU:Mara"
    assert entities["Mara"].frequency >= 2
    assert entities["Mara"].approved is False
    assert progress[-1] == (progress[-1][1], progress[-1][1])  # reached total


async def test_extract_skips_existing(tmp_path: Path) -> None:
    maker = _project(tmp_path / "b.hnt")
    service.add_entity(maker, entity_type="character", name="Mara")
    written = await extract_entities(
        maker=maker,
        provider=_Mock(),
        model="m",
        target_lang="ru",
        on_progress=lambda d, t: None,
        is_cancelled=lambda: False,
    )
    # Mara already exists → only "Black Sea" is added
    assert written == 1


async def test_extraction_manager_end_to_end(
    tmp_path: Path, app_db: Path, memory_keyring: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    import hnt.knowledge.extraction_manager as em
    from hnt.importing.segmentation import segment_plain_text
    from hnt.importing.service import import_book
    from hnt.projects.manager import get_project_manager
    from hnt.projects.schemas import ProjectCreate
    from hnt.providers import service as provider_service
    from hnt.providers.schemas import ProviderCreate
    from hnt.providers.types import ProviderType

    monkeypatch.setattr(em, "build_provider", lambda *a, **k: _Mock())

    manager = get_project_manager()
    manager.create(
        ProjectCreate(
            path=str(tmp_path / "book.hnt"), title="B", source_lang="en", target_lang="ru"
        )
    )
    project = manager.require_current()
    import_book(
        segment_plain_text("Глава 1\n\nThe hero met Mara today.\n\nMara smiled at Mara."),
        project.sessionmaker,
    )
    provider = provider_service.create_provider(
        ProviderCreate(provider_type=ProviderType.OPENAI, name="P", api_key="x")
    )
    try:
        job_id = await em.get_extraction_manager().start(provider_id=provider.id, model="m")
        final = await em.get_extraction_manager().wait(job_id)
        assert final.status == "completed"
        assert final.written >= 1
        assert "Mara" in {e.name for e in service.list_entities(project.sessionmaker)}
    finally:
        manager.close()
