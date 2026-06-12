"""OpenAI-compatible adapter (OpenAI, OpenRouter, DeepSeek, Mistral, Ollama)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

from openai import AsyncOpenAI, AsyncStream
from openai.types.chat import ChatCompletion, ChatCompletionChunk

from hnt.providers.llm.base import (
    DEFAULT_MAX_TOKENS,
    CompletionResult,
    ProviderError,
    StreamDone,
    StreamEvent,
    TextDelta,
    Usage,
)


class OpenAICompatProvider:
    """Wraps the OpenAI Chat Completions API (and compatible servers)."""

    def __init__(
        self,
        *,
        api_key: str | None,
        base_url: str,
        client: AsyncOpenAI | None = None,
        max_retries: int = 2,
    ) -> None:
        # Local servers (Ollama) accept any non-empty key.
        self._client = client or AsyncOpenAI(
            api_key=api_key or "not-needed", base_url=base_url, max_retries=max_retries
        )

    def _messages(self, system: str, user: str) -> list[dict[str, str]]:
        return [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ]

    async def complete(
        self,
        *,
        system: str,
        user: str,
        model: str,
        max_tokens: int = DEFAULT_MAX_TOKENS,
        temperature: float | None = None,
    ) -> CompletionResult:
        params: dict[str, Any] = {
            "model": model,
            "max_tokens": max_tokens,
            "messages": self._messages(system, user),
        }
        if temperature is not None:
            params["temperature"] = temperature
        try:
            resp: ChatCompletion = await self._client.chat.completions.create(**params)
        except Exception as exc:  # noqa: BLE001 — normalize all SDK errors
            raise ProviderError(str(exc)) from exc

        choice = resp.choices[0]
        usage = resp.usage
        return CompletionResult(
            text=choice.message.content or "",
            usage=Usage(
                usage.prompt_tokens if usage else 0,
                usage.completion_tokens if usage else 0,
            ),
            model=resp.model,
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
        params: dict[str, Any] = {
            "model": model,
            "max_tokens": max_tokens,
            "messages": self._messages(system, user),
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        if temperature is not None:
            params["temperature"] = temperature
        stream: AsyncStream[ChatCompletionChunk] = await self._client.chat.completions.create(
            **params
        )
        prompt_tokens = 0
        completion_tokens = 0
        result_model = model
        async for chunk in stream:
            if chunk.choices and chunk.choices[0].delta.content:
                yield TextDelta(chunk.choices[0].delta.content)
            if chunk.usage:
                prompt_tokens = chunk.usage.prompt_tokens
                completion_tokens = chunk.usage.completion_tokens
            if chunk.model:
                result_model = chunk.model
        yield StreamDone(usage=Usage(prompt_tokens, completion_tokens), model=result_model)
