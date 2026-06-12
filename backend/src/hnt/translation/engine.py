"""Translate a batch of segments and align the result back to each segment."""

from __future__ import annotations

from dataclasses import dataclass

from hnt.providers.llm.base import DEFAULT_MAX_TOKENS, TranslationProvider
from hnt.translation.context import (
    BuildContext,
    SegmentInput,
    build_translation_request,
)
from hnt.translation.parsing import parse_numbered


@dataclass(frozen=True)
class BatchResult:
    translations: list[str]  # aligned 1:1 with the input segments
    prompt_tokens: int
    completion_tokens: int


async def _translate_one(
    provider: TranslationProvider,
    ctx: BuildContext,
    segment: SegmentInput,
    *,
    model: str,
    max_tokens: int,
    temperature: float | None,
) -> tuple[str, int, int]:
    request = build_translation_request(ctx, [segment])
    result = await provider.complete(
        system=request.system,
        user=request.user,
        model=model,
        max_tokens=max_tokens,
        temperature=temperature,
    )
    parsed = parse_numbered(result.text, 1)
    text = parsed[0] if parsed else result.text.strip()
    return text, result.usage.prompt_tokens, result.usage.completion_tokens


async def translate_batch(
    provider: TranslationProvider,
    ctx: BuildContext,
    segments: list[SegmentInput],
    *,
    model: str,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    temperature: float | None = None,
) -> BatchResult:
    """Translate a batch; on numbering mismatch, fall back to per-segment calls."""
    request = build_translation_request(ctx, segments)
    result = await provider.complete(
        system=request.system,
        user=request.user,
        model=model,
        max_tokens=max_tokens,
        temperature=temperature,
    )
    parsed = parse_numbered(result.text, len(segments))
    if parsed is not None:
        return BatchResult(
            translations=parsed,
            prompt_tokens=result.usage.prompt_tokens,
            completion_tokens=result.usage.completion_tokens,
        )

    # Fallback: translate each segment alone (guarantees alignment).
    translations: list[str] = []
    prompt_tokens = result.usage.prompt_tokens  # the failed batch call still cost tokens
    completion_tokens = result.usage.completion_tokens
    for segment in segments:
        text, ptok, ctok = await _translate_one(
            provider, ctx, segment, model=model, max_tokens=max_tokens, temperature=temperature
        )
        translations.append(text)
        prompt_tokens += ptok
        completion_tokens += ctok
    return BatchResult(translations, prompt_tokens, completion_tokens)
