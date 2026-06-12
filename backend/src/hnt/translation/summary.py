"""Rolling chapter-summary generation for cross-chapter context."""

from __future__ import annotations

from hnt.providers.llm.base import ProviderError, TranslationProvider
from hnt.translation.context import estimate_tokens
from hnt.translation.prompts import language_name

_MAX_BODY_TOKENS = 6000
_SUMMARY_SYSTEM = (
    "You summarize a book chapter in 3-5 sentences to give a translator continuity "
    "context for later chapters. Capture key plot events, characters present, and any "
    "important named entities. Write the summary in {language}. Output only the summary."
)


async def generate_chapter_summary(
    provider: TranslationProvider,
    chapter_text: str,
    *,
    target_lang: str,
    model: str,
) -> tuple[str, int, int]:
    """Return ``(summary, prompt_tokens, completion_tokens)``. Best-effort: on
    provider error returns an empty summary and zero usage."""
    body = chapter_text
    cap = _MAX_BODY_TOKENS * 4
    if len(body) > cap:
        body = body[:cap]
    system = _SUMMARY_SYSTEM.format(language=language_name(target_lang))
    try:
        result = await provider.complete(system=system, user=body, model=model, max_tokens=400)
    except ProviderError:
        return "", 0, 0
    return (
        result.text.strip(),
        result.usage.prompt_tokens,
        result.usage.completion_tokens,
    )


def estimate_summary_input_tokens(chapter_text: str) -> int:
    return estimate_tokens(chapter_text[: _MAX_BODY_TOKENS * 4])
