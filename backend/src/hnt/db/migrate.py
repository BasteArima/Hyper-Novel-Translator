"""Programmatic Alembic runner for the app database.

Building the Alembic ``Config`` in code (rather than relying on a working-directory
``alembic.ini``) keeps migrations working inside the packaged desktop app.
"""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config

from hnt.paths import app_db_path

_MIGRATIONS_DIR = Path(__file__).parent / "migrations"


def _app_alembic_config() -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(_MIGRATIONS_DIR))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{app_db_path()}")
    return cfg


def migrate_app_db() -> None:
    """Upgrade the app database to the latest revision (creates it if missing)."""
    command.upgrade(_app_alembic_config(), "head")
