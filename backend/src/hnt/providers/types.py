"""Known provider types and their defaults."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class ProviderType(StrEnum):
    OPENAI = "openai"
    CLAUDE = "claude"
    GEMINI = "gemini"
    DEEPSEEK = "deepseek"
    MISTRAL = "mistral"
    OPENROUTER = "openrouter"
    OLLAMA = "ollama"


@dataclass(frozen=True)
class ProviderDefaults:
    base_url: str
    key_required: bool


DEFAULTS: dict[ProviderType, ProviderDefaults] = {
    ProviderType.OPENAI: ProviderDefaults("https://api.openai.com/v1", True),
    ProviderType.OPENROUTER: ProviderDefaults("https://openrouter.ai/api/v1", True),
    ProviderType.DEEPSEEK: ProviderDefaults("https://api.deepseek.com/v1", True),
    ProviderType.MISTRAL: ProviderDefaults("https://api.mistral.ai/v1", True),
    ProviderType.CLAUDE: ProviderDefaults("https://api.anthropic.com", True),
    ProviderType.GEMINI: ProviderDefaults("https://generativelanguage.googleapis.com", True),
    ProviderType.OLLAMA: ProviderDefaults("http://localhost:11434", False),
}

# Provider types that speak the OpenAI REST dialect (GET /models, Bearer auth).
OPENAI_COMPATIBLE = {
    ProviderType.OPENAI,
    ProviderType.OPENROUTER,
    ProviderType.DEEPSEEK,
    ProviderType.MISTRAL,
}


def default_base_url(provider_type: ProviderType) -> str:
    return DEFAULTS[provider_type].base_url


def key_required(provider_type: ProviderType) -> bool:
    return DEFAULTS[provider_type].key_required
