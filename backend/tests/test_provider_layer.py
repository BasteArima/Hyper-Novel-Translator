"""Tests for the Provider Layer adapters, factory, and fallback (no network)."""

from __future__ import annotations

from typing import Any, cast

import pytest
from anthropic import AsyncAnthropic
from openai import AsyncOpenAI

from hnt.providers.llm.base import (
    DEFAULT_MAX_TOKENS,
    CompletionResult,
    ProviderError,
    Usage,
)
from hnt.providers.llm.claude import ClaudeProvider
from hnt.providers.llm.factory import _ollama_chat_url, build_provider
from hnt.providers.llm.fallback import (
    AllProvidersFailedError,
    ChainProvider,
    FallbackProvider,
    ProviderTarget,
)
from hnt.providers.llm.openai_compat import OpenAICompatProvider
from hnt.providers.types import ProviderType


# --- Fake Anthropic client ---
class _Block:
    def __init__(self, text: str) -> None:
        self.type = "text"
        self.text = text


class _AntUsage:
    def __init__(self) -> None:
        self.input_tokens = 10
        self.output_tokens = 5


class _AntMessage:
    def __init__(self) -> None:
        self.content = [_Block("Привет, мир.")]
        self.usage = _AntUsage()
        self.model = "claude-opus-4-8"


class _AntMessages:
    def __init__(self, raise_error: bool = False) -> None:
        self.last_kwargs: dict[str, Any] = {}
        self._raise = raise_error

    async def create(self, **kwargs: Any) -> _AntMessage:
        self.last_kwargs = kwargs
        if self._raise:
            raise RuntimeError("boom")
        return _AntMessage()


class FakeAnthropic:
    def __init__(self, raise_error: bool = False) -> None:
        self.messages = _AntMessages(raise_error)


# --- Fake OpenAI client ---
class _OAIMessage:
    content = "Привет, мир."


class _OAIChoice:
    message = _OAIMessage()


class _OAIUsage:
    prompt_tokens = 12
    completion_tokens = 6


class _OAIResp:
    choices = [_OAIChoice()]
    usage = _OAIUsage()
    model = "gpt-x"


class _OAICompletions:
    def __init__(self) -> None:
        self.last_kwargs: dict[str, Any] = {}

    async def create(self, **kwargs: Any) -> _OAIResp:
        self.last_kwargs = kwargs
        return _OAIResp()


class _OAIChat:
    def __init__(self) -> None:
        self.completions = _OAICompletions()


class FakeOpenAI:
    def __init__(self) -> None:
        self.chat = _OAIChat()


async def test_claude_complete_omits_temperature() -> None:
    fake = FakeAnthropic()
    provider = ClaudeProvider(api_key="x", client=cast(AsyncAnthropic, fake))
    result = await provider.complete(
        system="sys", user="hello", model="claude-opus-4-8", temperature=0.7
    )
    assert result == CompletionResult("Привет, мир.", Usage(10, 5), "claude-opus-4-8")
    # Sampling params must never reach Claude (Opus 4.7/4.8 would 400).
    assert "temperature" not in fake.messages.last_kwargs


async def test_claude_errors_become_provider_error() -> None:
    fake = FakeAnthropic(raise_error=True)
    provider = ClaudeProvider(api_key="x", client=cast(AsyncAnthropic, fake))
    with pytest.raises(ProviderError):
        await provider.complete(system="s", user="u", model="claude-opus-4-8")


async def test_openai_compat_passes_temperature() -> None:
    fake = FakeOpenAI()
    provider = OpenAICompatProvider(
        api_key="x", base_url="https://api.openai.com/v1", client=cast(AsyncOpenAI, fake)
    )
    result = await provider.complete(system="sys", user="hello", model="gpt-x", temperature=0.5)
    assert result.text == "Привет, мир."
    assert result.usage == Usage(12, 6)
    assert fake.chat.completions.last_kwargs["temperature"] == 0.5


def test_factory_maps_types() -> None:
    assert isinstance(
        build_provider(ProviderType.CLAUDE, api_key="x", base_url=None), ClaudeProvider
    )
    assert isinstance(
        build_provider(ProviderType.OPENAI, api_key="x", base_url=None), OpenAICompatProvider
    )
    assert isinstance(
        build_provider(ProviderType.OLLAMA, api_key=None, base_url=None), OpenAICompatProvider
    )
    with pytest.raises(ProviderError):
        build_provider(ProviderType.GEMINI, api_key="x", base_url=None)


def test_ollama_url_gets_v1_suffix() -> None:
    assert _ollama_chat_url(None).endswith("/v1")
    assert _ollama_chat_url("http://host:11434").endswith("/v1")
    assert _ollama_chat_url("http://host:11434/v1") == "http://host:11434/v1"


async def test_fallback_uses_backup_on_error() -> None:
    fake_ok = FakeOpenAI()
    backup = OpenAICompatProvider(
        api_key="x", base_url="https://api.openai.com/v1", client=cast(AsyncOpenAI, fake_ok)
    )
    primary = ClaudeProvider(
        api_key="x", client=cast(AsyncAnthropic, FakeAnthropic(raise_error=True))
    )
    provider = FallbackProvider(primary, backup)
    result = await provider.complete(system="s", user="u", model="m")
    assert result.text == "Привет, мир."


class _OkProvider:
    def __init__(self, tag: str) -> None:
        self.tag = tag
        self.last_model: str | None = None

    async def complete(
        self,
        *,
        system: str,
        user: str,
        model: str,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        temperature: float | None = None,
    ) -> CompletionResult:
        self.last_model = model
        return CompletionResult(self.tag, Usage(1, 1), model)

    async def stream(self, **kwargs: Any) -> Any:  # pragma: no cover - unused
        raise NotImplementedError
        yield


class _FailProvider:
    def __init__(self, message: str) -> None:
        self.message = message

    async def complete(self, **kwargs: Any) -> CompletionResult:
        raise ProviderError(self.message)

    async def stream(self, **kwargs: Any) -> Any:  # pragma: no cover - unused
        raise NotImplementedError
        yield


async def test_chain_uses_backup_with_its_own_model() -> None:
    backup = _OkProvider("backup")
    chain = ChainProvider(
        [
            ProviderTarget(_FailProvider("primary down"), model="gpt-4o", label="A"),
            ProviderTarget(backup, model="claude-opus-4-8", label="B"),
        ]
    )
    result = await chain.complete(system="s", user="u", model="ignored")
    assert result.text == "backup"
    assert backup.last_model == "claude-opus-4-8"  # backup uses its own model, not the request's


async def test_chain_inherits_request_model_when_target_model_empty() -> None:
    ok = _OkProvider("ok")
    chain = ChainProvider([ProviderTarget(ok, label="A")])
    await chain.complete(system="s", user="u", model="from-request")
    assert ok.last_model == "from-request"


async def test_chain_all_fail_raises_aggregated() -> None:
    chain = ChainProvider(
        [
            ProviderTarget(_FailProvider("boom-1"), label="A"),
            ProviderTarget(_FailProvider("boom-2"), label="B"),
        ]
    )
    with pytest.raises(AllProvidersFailedError) as exc:
        await chain.complete(system="s", user="u", model="m")
    assert "boom-1" in str(exc.value)
    assert "boom-2" in str(exc.value)


def test_chain_requires_targets() -> None:
    with pytest.raises(ValueError):
        ChainProvider([])
