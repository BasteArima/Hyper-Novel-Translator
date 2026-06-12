"""Secure API-key storage via the OS keyring (Windows Credential Manager).

Keys are addressed by a ``key_ref`` string stored on the ProviderConfig row; the
secret itself never touches the database.
"""

from __future__ import annotations

import contextlib

import keyring
from keyring.errors import PasswordDeleteError

SERVICE_NAME = "HyperNovelTranslator"


def store_key(key_ref: str, secret: str) -> None:
    keyring.set_password(SERVICE_NAME, key_ref, secret)


def load_key(key_ref: str) -> str | None:
    return keyring.get_password(SERVICE_NAME, key_ref)


def delete_key(key_ref: str) -> None:
    with contextlib.suppress(PasswordDeleteError):  # already absent
        keyring.delete_password(SERVICE_NAME, key_ref)
