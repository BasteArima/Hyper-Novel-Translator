"""Lightweight provider connectivity checks (validate base URL + API key)."""

from __future__ import annotations

import contextlib
from dataclasses import dataclass, field

import httpx

from hnt.providers.schemas import ProviderTestResult
from hnt.providers.types import OPENAI_COMPATIBLE, ProviderType

_ANTHROPIC_VERSION = "2023-06-01"


@dataclass
class TestRequest:
    method: str
    url: str
    headers: dict[str, str] = field(default_factory=dict)
    params: dict[str, str] = field(default_factory=dict)


def build_test_request(provider_type: ProviderType, base_url: str, key: str | None) -> TestRequest:
    """Construct the HTTP request used to verify a provider's credentials."""
    base = base_url.rstrip("/")
    if provider_type in OPENAI_COMPATIBLE:
        headers = {"Authorization": f"Bearer {key}"} if key else {}
        return TestRequest("GET", f"{base}/models", headers=headers)
    if provider_type is ProviderType.CLAUDE:
        headers = {"x-api-key": key or "", "anthropic-version": _ANTHROPIC_VERSION}
        return TestRequest("GET", f"{base}/v1/models", headers=headers)
    if provider_type is ProviderType.GEMINI:
        return TestRequest("GET", f"{base}/v1beta/models", params={"key": key or ""})
    if provider_type is ProviderType.OLLAMA:
        return TestRequest("GET", f"{base}/api/tags")
    raise ValueError(f"Unknown provider type: {provider_type}")


def _count_models(payload: object) -> int | None:
    if isinstance(payload, dict):
        for field_name in ("data", "models"):
            value = payload.get(field_name)
            if isinstance(value, list):
                return len(value)
    return None


async def test_connection(
    provider_type: ProviderType, base_url: str, key: str | None
) -> ProviderTestResult:
    request = build_test_request(provider_type, base_url, key)
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.request(
                request.method, request.url, headers=request.headers, params=request.params
            )
    except httpx.HTTPError as exc:
        return ProviderTestResult(ok=False, detail=f"Сетевая ошибка: {exc}")

    if resp.status_code < 400:
        count = None
        with contextlib.suppress(ValueError):
            count = _count_models(resp.json())
        return ProviderTestResult(
            ok=True, status=resp.status_code, detail="Соединение успешно", model_count=count
        )
    return ProviderTestResult(
        ok=False, status=resp.status_code, detail=resp.text[:300] or resp.reason_phrase
    )
