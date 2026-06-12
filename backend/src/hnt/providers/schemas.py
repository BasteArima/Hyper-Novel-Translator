"""Pydantic models for provider configuration endpoints."""

from __future__ import annotations

from pydantic import BaseModel, Field

from hnt.providers.types import ProviderType


class ProviderCreate(BaseModel):
    provider_type: ProviderType
    name: str
    base_url: str | None = None
    default_model: str | None = None
    enabled: bool = True
    # Optional secret; stored in the OS keyring, never echoed back.
    api_key: str | None = None


class ProviderUpdate(BaseModel):
    name: str | None = None
    base_url: str | None = None
    default_model: str | None = None
    enabled: bool | None = None
    # None = leave key unchanged; "" = clear key; non-empty = replace key.
    api_key: str | None = None


class ProviderInfo(BaseModel):
    id: int
    provider_type: ProviderType
    name: str
    base_url: str | None
    default_model: str | None
    enabled: bool
    has_key: bool = Field(description="Whether an API key is stored for this provider")


class ProviderTestResult(BaseModel):
    ok: bool
    status: int | None = None
    detail: str
    model_count: int | None = None
