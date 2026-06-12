"""Tests for provider config CRUD, key storage, and test-request building."""

from __future__ import annotations

from pathlib import Path

from hnt.providers import service
from hnt.providers.connection import build_test_request
from hnt.providers.schemas import ProviderCreate, ProviderUpdate
from hnt.providers.types import ProviderType


def test_crud_with_key(app_db: Path, memory_keyring: None) -> None:
    info = service.create_provider(
        ProviderCreate(
            provider_type=ProviderType.OPENAI,
            name="My OpenAI",
            api_key="sk-secret",
        )
    )
    assert info.has_key
    assert info.base_url is not None and info.base_url.endswith("/v1")

    _, secret = service.get_provider_secret(info.id)
    assert secret == "sk-secret"

    cleared = service.update_provider(info.id, ProviderUpdate(api_key=""))
    assert not cleared.has_key
    _, secret_after = service.get_provider_secret(info.id)
    assert secret_after is None

    service.delete_provider(info.id)
    assert service.list_providers() == []


def test_local_provider_needs_no_key(app_db: Path, memory_keyring: None) -> None:
    info = service.create_provider(ProviderCreate(provider_type=ProviderType.OLLAMA, name="Local"))
    assert not info.has_key
    assert info.base_url == "http://localhost:11434"


def test_build_test_request_variants() -> None:
    openai = build_test_request(ProviderType.OPENAI, "https://api.openai.com/v1", "k")
    assert openai.url.endswith("/v1/models")
    assert openai.headers["Authorization"] == "Bearer k"

    claude = build_test_request(ProviderType.CLAUDE, "https://api.anthropic.com", "k")
    assert claude.url.endswith("/v1/models")
    assert claude.headers["x-api-key"] == "k"

    gemini = build_test_request(ProviderType.GEMINI, "https://gen.example", "k")
    assert gemini.params["key"] == "k"

    ollama = build_test_request(ProviderType.OLLAMA, "http://localhost:11434", None)
    assert ollama.url.endswith("/api/tags")
