"""Provider configuration and connection-test endpoints."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from hnt.providers import service
from hnt.providers.connection import test_connection
from hnt.providers.schemas import (
    ProviderCreate,
    ProviderInfo,
    ProviderTestResult,
    ProviderUpdate,
)
from hnt.providers.service import ProviderNotFoundError
from hnt.providers.types import default_base_url

router = APIRouter(prefix="/providers", tags=["providers"])


@router.get("", response_model=list[ProviderInfo])
async def list_providers() -> list[ProviderInfo]:
    return service.list_providers()


@router.post("", response_model=ProviderInfo, status_code=status.HTTP_201_CREATED)
async def create_provider(data: ProviderCreate) -> ProviderInfo:
    return service.create_provider(data)


@router.patch("/{provider_id}", response_model=ProviderInfo)
async def update_provider(provider_id: int, data: ProviderUpdate) -> ProviderInfo:
    try:
        return service.update_provider(provider_id, data)
    except ProviderNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Provider not found") from exc


@router.delete("/{provider_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_provider(provider_id: int) -> None:
    try:
        service.delete_provider(provider_id)
    except ProviderNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Provider not found") from exc


@router.post("/{provider_id}/test", response_model=ProviderTestResult)
async def test_provider(provider_id: int) -> ProviderTestResult:
    try:
        info, secret = service.get_provider_secret(provider_id)
    except ProviderNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Provider not found") from exc
    base_url = info.base_url or default_base_url(info.provider_type)
    return await test_connection(info.provider_type, base_url, secret)
