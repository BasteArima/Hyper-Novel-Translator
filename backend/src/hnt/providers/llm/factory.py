"""Build a TranslationProvider from a provider type + credentials."""

from __future__ import annotations

from hnt.providers.llm.base import ProviderError, TranslationProvider
from hnt.providers.llm.claude import ClaudeProvider
from hnt.providers.llm.openai_compat import OpenAICompatProvider
from hnt.providers.types import OPENAI_COMPATIBLE, ProviderType, default_base_url


def _ollama_chat_url(base_url: str | None) -> str:
    base = (base_url or default_base_url(ProviderType.OLLAMA)).rstrip("/")
    return base if base.endswith("/v1") else f"{base}/v1"


def build_provider(
    provider_type: ProviderType,
    *,
    api_key: str | None,
    base_url: str | None,
    max_retries: int = 2,
) -> TranslationProvider:
    """Construct the adapter for a provider type. Raises for unsupported types."""
    if provider_type is ProviderType.CLAUDE:
        return ClaudeProvider(api_key=api_key, base_url=base_url, max_retries=max_retries)
    if provider_type in OPENAI_COMPATIBLE:
        return OpenAICompatProvider(
            api_key=api_key,
            base_url=base_url or default_base_url(provider_type),
            max_retries=max_retries,
        )
    if provider_type is ProviderType.OLLAMA:
        return OpenAICompatProvider(
            api_key=api_key, base_url=_ollama_chat_url(base_url), max_retries=max_retries
        )
    # Gemini and any future native protocols land here until adapters exist.
    raise ProviderError(f"Provider type not supported yet: {provider_type}")
