"""Tests for model comparison (Stage 4.4)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

import pytest

from hnt.comparison.service import VariantSpec, compare_segment
from hnt.db.engine import create_project_db, project_sessionmaker
from hnt.db.project_models import Chapter, GlossaryEntry, Project, Segment
from hnt.providers.llm.base import DEFAULT_MAX_TOKENS, CompletionResult, StreamEvent, Usage


class _Mock:
    """Echoes the segment number with a tag so each variant is distinguishable."""

    def __init__(self, tag: str) -> None:
        self.tag = tag

    async def complete(
        self,
        *,
        system: str,
        user: str,
        model: str,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        temperature: float | None = None,
    ) -> CompletionResult:
        return CompletionResult(f"[1] {self.tag}-{model}", Usage(7, 4), model)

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


class _Boom:
    async def complete(self, **kwargs: object) -> CompletionResult:
        raise RuntimeError("provider down")

    async def stream(self, **kwargs: object) -> AsyncIterator[StreamEvent]:
        raise NotImplementedError
        yield  # pragma: no cover


def _project(path: Path) -> tuple[object, int]:
    maker = project_sessionmaker(create_project_db(path))
    with maker.begin() as session:
        project = Project(title="B", source_lang="en", target_lang="ru")
        chapter = Chapter(position=0, title="One")
        project.chapters = [chapter]
        session.add(project)
        session.add(GlossaryEntry(source="dragon", target="дракон"))
        session.flush()
        seg = Segment(chapter_id=chapter.id, position=0, source_text="A dragon flew.")
        session.add(seg)
        session.flush()
        seg_id = seg.id
    return maker, seg_id


async def test_compare_runs_each_variant(
    tmp_path: Path, app_db: Path, memory_keyring: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    import hnt.comparison.service as cs
    from hnt.providers import service as provider_service
    from hnt.providers.schemas import ProviderCreate
    from hnt.providers.types import ProviderType

    maker, seg_id = _project(tmp_path / "b.hnt")

    p1 = provider_service.create_provider(
        ProviderCreate(provider_type=ProviderType.OPENAI, name="A", api_key="x")
    )
    p2 = provider_service.create_provider(
        ProviderCreate(provider_type=ProviderType.CLAUDE, name="B", api_key="y")
    )

    def fake_build(ptype, **kwargs):  # type: ignore[no-untyped-def]
        return _Mock("A") if str(ptype) == "openai" else _Mock("B")

    monkeypatch.setattr(cs, "build_provider", fake_build)

    results = await compare_segment(
        maker,
        segment_id=seg_id,
        variants=[
            VariantSpec(provider_id=p1.id, model="gpt-4o"),
            VariantSpec(provider_id=p2.id, model="claude-opus-4-8"),
        ],
    )
    assert len(results) == 2
    assert results[0].text == "A-gpt-4o"
    assert results[1].text == "B-claude-opus-4-8"
    assert all(r.error is None for r in results)
    assert results[0].prompt_tokens == 7


async def test_compare_isolates_variant_failure(
    tmp_path: Path, app_db: Path, memory_keyring: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    import hnt.comparison.service as cs
    from hnt.providers import service as provider_service
    from hnt.providers.schemas import ProviderCreate
    from hnt.providers.types import ProviderType

    maker, seg_id = _project(tmp_path / "b.hnt")
    p1 = provider_service.create_provider(
        ProviderCreate(provider_type=ProviderType.OPENAI, name="A", api_key="x")
    )
    p2 = provider_service.create_provider(
        ProviderCreate(provider_type=ProviderType.CLAUDE, name="B", api_key="y")
    )

    def fake_build(ptype, **kwargs):  # type: ignore[no-untyped-def]
        return _Mock("A") if str(ptype) == "openai" else _Boom()

    monkeypatch.setattr(cs, "build_provider", fake_build)

    results = await compare_segment(
        maker,
        segment_id=seg_id,
        variants=[
            VariantSpec(provider_id=p1.id, model="gpt-4o"),
            VariantSpec(provider_id=p2.id, model="claude-opus-4-8"),
        ],
    )
    assert results[0].error is None and results[0].text == "A-gpt-4o"
    assert results[1].error is not None and "provider down" in results[1].error
