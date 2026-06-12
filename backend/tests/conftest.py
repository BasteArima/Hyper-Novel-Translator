"""Shared test fixtures."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import keyring
import pytest
from keyring.backend import KeyringBackend
from keyring.errors import PasswordDeleteError

import hnt.db.engine as engine_mod
import hnt.db.migrate as migrate_mod


class MemoryKeyring(KeyringBackend):
    """In-memory keyring backend so tests never touch the real OS store."""

    priority = 1

    def __init__(self) -> None:
        super().__init__()
        self._store: dict[tuple[str, str], str] = {}

    def get_password(self, service: str, username: str) -> str | None:
        return self._store.get((service, username))

    def set_password(self, service: str, username: str, password: str) -> None:
        self._store[(service, username)] = password

    def delete_password(self, service: str, username: str) -> None:
        if (service, username) not in self._store:
            raise PasswordDeleteError("not found")
        del self._store[(service, username)]


@pytest.fixture
def memory_keyring() -> Iterator[None]:
    previous = keyring.get_keyring()
    keyring.set_keyring(MemoryKeyring())
    try:
        yield
    finally:
        keyring.set_keyring(previous)


@pytest.fixture
def app_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Redirect the global app database to a temp file and migrate it."""
    db_path = tmp_path / "app.db"
    monkeypatch.setattr(engine_mod, "app_db_path", lambda: db_path)
    monkeypatch.setattr(migrate_mod, "app_db_path", lambda: db_path)
    engine_mod.get_app_engine.cache_clear()
    engine_mod.get_app_sessionmaker.cache_clear()
    migrate_mod.migrate_app_db()
    try:
        yield db_path
    finally:
        engine_mod.get_app_engine.cache_clear()
        engine_mod.get_app_sessionmaker.cache_clear()
