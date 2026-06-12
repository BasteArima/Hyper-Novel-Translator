"""Fallback chain: try providers in order, switching on failure.

``ChainProvider`` tries each :class:`ProviderTarget` in turn. A target may carry its
own model (so a backup on a different provider can use a model that provider actually
serves); when a target's model is empty it inherits the model passed to ``complete``.
Each failed attempt is logged; if all targets fail, an :class:`AllProvidersFailedError`
is raised carrying every underlying error so the UI can show what went wrong.

``FallbackProvider(primary, backup)`` is kept as a thin two-target convenience.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass

from hnt.logging import get_logger
from hnt.providers.llm.base import (
    DEFAULT_MAX_TOKENS,
    CompletionResult,
    ProviderError,
    StreamEvent,
    TranslationProvider,
)

log = get_logger("hnt.providers")


class AllProvidersFailedError(ProviderError):
    """Every provider in the fallback chain failed."""


@dataclass(frozen=True)
class ProviderTarget:
    provider: TranslationProvider
    model: str = ""  # empty → use the model passed to complete()/stream()
    label: str = ""  # human-readable name for logs/errors


class ChainProvider:
    """Try a sequence of provider targets, falling back on :class:`ProviderError`."""

    def __init__(self, targets: list[ProviderTarget]) -> None:
        if not targets:
            raise ValueError("ChainProvider requires at least one target")
        self._targets = targets

    def _name(self, target: ProviderTarget, model: str) -> str:
        return target.label or model or "provider"

    async def complete(
        self,
        *,
        system: str,
        user: str,
        model: str,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        temperature: float | None = None,
    ) -> CompletionResult:
        errors: list[str] = []
        for attempt, target in enumerate(self._targets):
            use_model = target.model or model
            name = self._name(target, use_model)
            try:
                result = await target.provider.complete(
                    system=system,
                    user=user,
                    model=use_model,
                    max_tokens=max_tokens,
                    temperature=temperature,
                )
                if attempt > 0:
                    log.warning(
                        "provider.fallback_succeeded", attempt=attempt, target=name, model=use_model
                    )
                return result
            except ProviderError as exc:
                log.warning("provider.attempt_failed", attempt=attempt, target=name, error=str(exc))
                errors.append(f"{name}: {exc}")
        raise AllProvidersFailedError("Все провайдеры недоступны — " + "; ".join(errors))

    async def stream(
        self,
        *,
        system: str,
        user: str,
        model: str,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        temperature: float | None = None,
    ) -> AsyncIterator[StreamEvent]:
        errors: list[str] = []
        for attempt, target in enumerate(self._targets):
            use_model = target.model or model
            name = self._name(target, use_model)
            yielded = False
            try:
                async for event in target.provider.stream(
                    system=system,
                    user=user,
                    model=use_model,
                    max_tokens=max_tokens,
                    temperature=temperature,
                ):
                    yielded = True
                    yield event
                if attempt > 0:
                    log.warning("provider.fallback_succeeded", attempt=attempt, target=name)
                return
            except Exception as exc:  # noqa: BLE001 — any mid-stream failure
                if yielded:
                    raise
                log.warning("provider.attempt_failed", attempt=attempt, target=name, error=str(exc))
                errors.append(f"{name}: {exc}")
        raise AllProvidersFailedError("Все провайдеры недоступны — " + "; ".join(errors))


class FallbackProvider(ChainProvider):
    """Route to ``primary``; on :class:`ProviderError`, retry on ``backup``."""

    def __init__(self, primary: TranslationProvider, backup: TranslationProvider) -> None:
        super().__init__(
            [ProviderTarget(primary, label="primary"), ProviderTarget(backup, label="backup")]
        )
