"""Tests for the Context Builder and system-prompt construction."""

from __future__ import annotations

from hnt.db.project_models import TranslationMode
from hnt.translation.context import (
    BuildContext,
    CharacterContext,
    GlossaryItem,
    PriorPair,
    SegmentInput,
    TMEntry,
    build_translation_request,
    relevant_tm,
)
from hnt.translation.prompts import build_system_prompt, render_style_directives


def test_system_prompt_has_languages_mode_and_format() -> None:
    system = build_system_prompt(
        source_lang="en", target_lang="ru", mode=TranslationMode.LITERARY.value, style_params={}
    )
    assert "from English to Russian" in system
    assert "Mode: literary" in system
    assert "[N] numbering" in system


def test_style_directives_only_for_non_neutral() -> None:
    assert render_style_directives({"humor": 50}) == ""
    directives = render_style_directives({"literariness": 90, "slang": 10})
    assert "literary prose" in directives
    assert "neutralize slang" in directives


def test_relevant_tm_filters_by_batch() -> None:
    entries = [TMEntry("Harry", "Гарри"), TMEntry("Dumbledore", "Дамблдор")]
    segments = [SegmentInput(0, "Harry walked in.")]
    result = relevant_tm(entries, segments)
    assert [e.source for e in result] == ["Harry"]


def test_build_request_numbers_and_includes_glossary() -> None:
    ctx = BuildContext(
        source_lang="en",
        target_lang="ru",
        mode=TranslationMode.LITERARY.value,
        tm_entries=[TMEntry("Harry", "Гарри")],
        summary="Previously, Harry arrived at the castle.",
        prior_pairs=[PriorPair("Hello.", "Здравствуйте.")],
    )
    segments = [SegmentInput(0, "Harry smiled."), SegmentInput(1, "He left.")]
    request = build_translation_request(ctx, segments)

    assert request.segment_count == 2
    assert "[1] Harry smiled." in request.user
    assert "[2] He left." in request.user
    assert "Harry → Гарри" in request.user
    assert "Summary of previous chapters" in request.user
    assert "Здравствуйте." in request.user


def test_glossary_priority_and_keep_original() -> None:
    ctx = BuildContext(
        source_lang="en",
        target_lang="ru",
        mode=TranslationMode.LITERARY.value,
        tm_entries=[TMEntry("Harry", "Гарри-TM")],  # overridden by glossary
        glossary=[
            GlossaryItem("Harry", "Гарри"),
            GlossaryItem("Acme", "", keep_original=True),
        ],
    )
    segments = [SegmentInput(0, "Harry visited Acme.")]
    request = build_translation_request(ctx, segments)

    assert "Harry → Гарри" in request.user
    assert "Гарри-TM" not in request.user  # glossary wins over TM
    assert "Keep verbatim" in request.user
    assert "Acme" in request.user


def test_character_voices_included_when_mentioned() -> None:
    ctx = BuildContext(
        source_lang="en",
        target_lang="ru",
        mode=TranslationMode.LITERARY.value,
        characters=[
            CharacterContext(name="Mara", speech="terse, poetic", gender="female"),
            CharacterContext(name="Dren", aliases=("the smith",), personality="gruff"),
        ],
    )
    segments = [SegmentInput(0, "Mara spoke to the smith.")]
    request = build_translation_request(ctx, segments)

    assert "Character voices" in request.user
    assert "Mara (female)" in request.user
    assert "terse, poetic" in request.user
    assert "Dren" in request.user  # matched via alias "the smith"


def test_tiny_budget_keeps_batch_drops_context() -> None:
    ctx = BuildContext(
        source_lang="en",
        target_lang="ru",
        mode=TranslationMode.LITERARY.value,
        summary="A very long summary " * 100,
        prior_pairs=[PriorPair("a", "б"), PriorPair("c", "д")],
        context_token_budget=30,
    )
    segments = [SegmentInput(0, "Short.")]
    request = build_translation_request(ctx, segments)

    assert "[1] Short." in request.user  # batch is never dropped
    assert "Recently translated passages" not in request.user
