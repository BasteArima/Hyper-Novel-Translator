"""End-to-end test for RunManager: start a run, await it, verify DB results."""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

import pytest

import hnt.translation.run_manager as run_manager_mod
from hnt.db.project_models import Chapter, RunStatus, Segment, Translation
from hnt.importing.segmentation import segment_plain_text
from hnt.importing.service import import_book
from hnt.projects.manager import get_project_manager
from hnt.projects.schemas import ProjectCreate
from hnt.providers import service
from hnt.providers.llm.base import DEFAULT_MAX_TOKENS, CompletionResult, StreamEvent, Usage
from hnt.providers.schemas import ProviderCreate
from hnt.providers.types import ProviderType
from hnt.translation.run_manager import get_run_manager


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
        import re

        pairs = re.findall(r"^\s*\[(\d+)\]\s?(.*)$", user, re.M)
        if not pairs:
            return CompletionResult("summary", Usage(2, 1), model)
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


async def test_run_manager_translates_chapter(
    tmp_path: Path, app_db: Path, memory_keyring: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(run_manager_mod, "build_provider", lambda *a, **k: _Mock())

    manager = get_project_manager()
    manager.create(
        ProjectCreate(
            path=str(tmp_path / "book.hnt"), title="B", source_lang="en", target_lang="ru"
        )
    )
    project = manager.require_current()
    import_book(segment_plain_text("Глава 1\n\nHello.\n\nThe end."), project.sessionmaker)

    provider = service.create_provider(
        ProviderCreate(provider_type=ProviderType.OPENAI, name="P", api_key="x")
    )
    with project.sessionmaker() as session:
        chapter_id = session.query(Chapter).one().id

    try:
        run_id = await get_run_manager().start(
            scope="chapter",
            target_id=chapter_id,
            provider_id=provider.id,
            model="claude-opus-4-8",
        )
        final = await get_run_manager().wait(run_id)

        assert final.status == RunStatus.COMPLETED.value
        assert final.segments_done == 2
        with project.sessionmaker() as session:
            contents = [t.content for t in session.query(Translation).order_by(Translation.id)]
            assert contents == ["RU:Hello.", "RU:The end."]
            assert {s.status for s in session.query(Segment)} == {"translated"}
    finally:
        manager.close()
