"""Claude (Anthropic) adapter."""

from __future__ import annotations

from collections.abc import AsyncIterator

from anthropic import AsyncAnthropic

from hnt.providers.llm.base import (
    DEFAULT_MAX_TOKENS,
    CompletionResult,
    ProviderError,
    StreamDone,
    StreamEvent,
    TextDelta,
    Usage,
)


class ClaudeProvider:
    """Wraps the Anthropic Messages API.

    Sampling params (``temperature`` etc.) are intentionally never sent — Claude
    Opus 4.7/4.8 reject them with a 400.
    """

    def __init__(
        self,
        *,
        api_key: str | None,
        base_url: str | None = None,
        client: AsyncAnthropic | None = None,
        max_retries: int = 2,
    ) -> None:
        self._client = client or AsyncAnthropic(
            api_key=api_key, base_url=base_url, max_retries=max_retries
        )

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
            message = await self._client.messages.create(
                model=model,
                max_tokens=max_tokens,
                system=system,
                messages=[{"role": "user", "content": user}],
            )
        except Exception as exc:  # noqa: BLE001 — normalize all SDK errors
            raise ProviderError(str(exc)) from exc

        text = "".join(block.text for block in message.content if block.type == "text")
        return CompletionResult(
            text=text,
            usage=Usage(message.usage.input_tokens, message.usage.output_tokens),
            model=message.model,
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
        async with self._client.messages.stream(
            model=model,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
        ) as stream:
            async for text in stream.text_stream:
                yield TextDelta(text)
            final = await stream.get_final_message()
            yield StreamDone(
                usage=Usage(final.usage.input_tokens, final.usage.output_tokens),
                model=final.model,
            )
