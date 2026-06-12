"""CRUD for provider configurations, coordinating the DB row and the keyring."""

from __future__ import annotations

from hnt.db.app_models import ProviderConfig
from hnt.db.engine import get_app_sessionmaker
from hnt.providers import keys
from hnt.providers.schemas import ProviderCreate, ProviderInfo, ProviderUpdate
from hnt.providers.types import ProviderType, default_base_url


class ProviderNotFoundError(Exception):
    """Requested provider id does not exist."""


def _key_ref(provider_id: int) -> str:
    return f"provider-{provider_id}"


def _to_info(row: ProviderConfig) -> ProviderInfo:
    return ProviderInfo(
        id=row.id,
        provider_type=ProviderType(row.provider_type),
        name=row.name,
        base_url=row.base_url,
        default_model=row.default_model,
        enabled=row.enabled,
        has_key=bool(row.key_ref),
    )


def list_providers() -> list[ProviderInfo]:
    sessionmaker = get_app_sessionmaker()
    with sessionmaker() as session:
        rows = session.query(ProviderConfig).order_by(ProviderConfig.id).all()
        return [_to_info(row) for row in rows]


def create_provider(data: ProviderCreate) -> ProviderInfo:
    sessionmaker = get_app_sessionmaker()
    with sessionmaker.begin() as session:
        row = ProviderConfig(
            provider_type=data.provider_type.value,
            name=data.name,
            base_url=data.base_url or default_base_url(data.provider_type),
            default_model=data.default_model,
            enabled=data.enabled,
        )
        session.add(row)
        session.flush()  # assign row.id
        if data.api_key:
            ref = _key_ref(row.id)
            keys.store_key(ref, data.api_key)
            row.key_ref = ref
        return _to_info(row)


def update_provider(provider_id: int, data: ProviderUpdate) -> ProviderInfo:
    sessionmaker = get_app_sessionmaker()
    with sessionmaker.begin() as session:
        row = session.get(ProviderConfig, provider_id)
        if row is None:
            raise ProviderNotFoundError(str(provider_id))

        if data.name is not None:
            row.name = data.name
        if data.base_url is not None:
            row.base_url = data.base_url
        if data.default_model is not None:
            row.default_model = data.default_model
        if data.enabled is not None:
            row.enabled = data.enabled

        if data.api_key is not None:
            ref = row.key_ref or _key_ref(row.id)
            if data.api_key == "":
                keys.delete_key(ref)
                row.key_ref = None
            else:
                keys.store_key(ref, data.api_key)
                row.key_ref = ref
        return _to_info(row)


def delete_provider(provider_id: int) -> None:
    sessionmaker = get_app_sessionmaker()
    with sessionmaker.begin() as session:
        row = session.get(ProviderConfig, provider_id)
        if row is None:
            raise ProviderNotFoundError(str(provider_id))
        if row.key_ref:
            keys.delete_key(row.key_ref)
        session.delete(row)


def get_provider_secret(provider_id: int) -> tuple[ProviderInfo, str | None]:
    """Return provider info plus its decrypted API key (for connection tests)."""
    sessionmaker = get_app_sessionmaker()
    with sessionmaker() as session:
        row = session.get(ProviderConfig, provider_id)
        if row is None:
            raise ProviderNotFoundError(str(provider_id))
        secret = keys.load_key(row.key_ref) if row.key_ref else None
        return _to_info(row), secret
