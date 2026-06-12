"""Fallback wrapper: try a primary provider, fall back to a backup on failure."""

from __future__ import annotations

from collections.abc import AsyncIterator

from hnt.providers.llm.base import (
    DEFAULT_MAX_TOKENS,
    CompletionResult,
    ProviderError,
    StreamEvent,
    TranslationProvider,
)


class FallbackProvider:
    """Routes to ``primary``; on ProviderError, retries the call on ``backup``."""

    def __init__(self, primary: TranslationProvider, backup: TranslationProvider) -> None:
        self._primary = primary
        self._backup = backup

    async def complete(
        self,
        *,
        system: str,
        user: str,
        model: str,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        temperature: float | None = None,
    ) -> CompletionResult:
        try:
            return await self._primary.complete(
                system=system,
                user=user,
                model=model,
                max_tokens=max_tokens,
                temperature=temperature,
            )
        except ProviderError:
            return await self._backup.complete(
                system=system,
                user=user,
                model=model,
                max_tokens=max_tokens,
                temperature=temperature,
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
        # Fall back only if the primary fails before emitting anything.
        yielded = False
        try:
            async for event in self._primary.stream(
                system=system,
                user=user,
                model=model,
                max_tokens=max_tokens,
                temperature=temperature,
            ):
                yielded = True
                yield event
            return
        except Exception:  # noqa: BLE001 — any mid-stream failure
            if yielded:
                raise
        async for event in self._backup.stream(
            system=system, user=user, model=model, max_tokens=max_tokens, temperature=temperature
        ):
            yield event
