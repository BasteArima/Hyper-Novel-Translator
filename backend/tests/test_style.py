"""Tests for the Style Analyzer and style-profile injection into the prompt."""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path

from hnt.db.engine import create_project_db, project_sessionmaker
from hnt.db.project_models import Chapter, Project, Segment, TranslationMode
from hnt.providers.llm.base import DEFAULT_MAX_TOKENS, CompletionResult, StreamEvent, Usage
from hnt.style.analyzer import analyze_style
from hnt.translation.prompts import build_system_prompt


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
        return CompletionResult(
            "Тёмное фэнтези, от третьего лица, формальный тон.", Usage(9, 4), model
        )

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


def test_style_profile_in_system_prompt() -> None:
    prompt = build_system_prompt(
        source_lang="en",
        target_lang="ru",
        mode=TranslationMode.LITERARY.value,
        style_params={},
        style_profile={"summary": "Dark fantasy, third person, formal."},
    )
    assert "Detected style profile" in prompt
    assert "Dark fantasy, third person, formal." in prompt


async def test_analyze_style_persists_profile(tmp_path: Path) -> None:
    maker = project_sessionmaker(create_project_db(tmp_path / "b.hnt"))
    with maker.begin() as session:
        project = Project(title="B", source_lang="en", target_lang="ru")
        chapter = Chapter(position=0)
        chapter.segments = [Segment(position=0, source_text="The hero walked into the dark.")]
        project.chapters = [chapter]
        session.add(project)

    profile = await analyze_style(maker=maker, provider=_Mock(), model="m")
    assert "фэнтези" in profile["summary"]

    with maker() as session:
        saved = session.query(Project).one()
        assert saved.style_profile == profile
