"""Provider-layer data types and the TranslationProvider protocol."""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

DEFAULT_MAX_TOKENS = 8000


@dataclass(frozen=True)
class Usage:
    prompt_tokens: int
    completion_tokens: int


@dataclass(frozen=True)
class CompletionResult:
    text: str
    usage: Usage
    model: str


@dataclass(frozen=True)
class TextDelta:
    """A streamed chunk of output text."""

    text: str


@dataclass(frozen=True)
class StreamDone:
    """Terminal stream event carrying final usage."""

    usage: Usage
    model: str


StreamEvent = TextDelta | StreamDone


class ProviderError(Exception):
    """A provider call failed (network, auth, rate limit after retries, etc.)."""


@runtime_checkable
class TranslationProvider(Protocol):
    """Uniform interface implemented by every backend adapter."""

    async def complete(
        self,
        *,
        system: str,
        user: str,
        model: str,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        temperature: float | None = None,
    ) -> CompletionResult: ...

    def stream(
        self,
        *,
        system: str,
        user: str,
        model: str,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        temperature: float | None = None,
    ) -> AsyncIterator[StreamEvent]: ...
