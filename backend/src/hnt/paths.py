"""Application data directories.

All runtime data that is *not* part of a user's `.hnt` project lives under a single
per-user app-data directory (the app DB with global settings/providers, logs, cache).
On Windows this resolves to ``%APPDATA%\\HyperNovelTranslator``.
"""

from __future__ import annotations

import os
from functools import cache
from pathlib import Path

from platformdirs import PlatformDirs

APP_NAME = "HyperNovelTranslator"

# appauthor=False keeps the path flat: %APPDATA%\HyperNovelTranslator
# (instead of %APPDATA%\<author>\<appname>).
_dirs = PlatformDirs(appname=APP_NAME, appauthor=False, roaming=True)


@cache
def app_data_dir() -> Path:
    """Root directory for all per-user app data. Created on first access."""
    path = Path(_dirs.user_data_dir)
    path.mkdir(parents=True, exist_ok=True)
    return path


@cache
def logs_dir() -> Path:
    path = app_data_dir() / "logs"
    path.mkdir(parents=True, exist_ok=True)
    return path


@cache
def cache_dir() -> Path:
    path = Path(_dirs.user_cache_dir)
    path.mkdir(parents=True, exist_ok=True)
    return path


def app_db_path() -> Path:
    """Path to the global app database (settings, providers, recent projects)."""
    return app_data_dir() / "app.db"


def frontend_dist_dir() -> Path | None:
    """Locate the built frontend (``frontend/dist``), or ``None`` if not built.

    Resolution order: ``HNT_FRONTEND_DIST`` env override (set by the packaged app,
    task 0.8), then the in-repo dev build directory.
    """
    override = os.environ.get("HNT_FRONTEND_DIST")
    if override:
        path = Path(override)
        return path if path.is_dir() else None
    dev_dist = Path(__file__).resolve().parents[3] / "frontend" / "dist"
    return dev_dist if dev_dist.is_dir() else None
