"""Lightweight update check against GitHub Releases (Stage 7.6).

Asks the GitHub API for the latest release of the configured repo and compares its tag
with the running version. No own server, no auto-install — the app just notifies the
user and links to the release page where the installer can be downloaded. The repo is
configurable via ``HNT_UPDATE_REPO`` (``owner/name``); network/parse errors degrade to
"no update" so a check never blocks the app.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Any

import httpx

from hnt import __version__

DEFAULT_REPO = "BasteArima/Hyper-Novel-Translator"


@dataclass(frozen=True)
class UpdateInfo:
    current: str
    latest: str | None
    update_available: bool
    url: str | None


def _version_tuple(value: str) -> tuple[int, ...]:
    return tuple(int(n) for n in re.findall(r"\d+", value))


def is_newer(latest: str, current: str) -> bool:
    return _version_tuple(latest) > _version_tuple(current)


def _repo() -> str:
    return os.environ.get("HNT_UPDATE_REPO", DEFAULT_REPO)


def fetch_latest_release(repo: str) -> dict[str, Any] | None:
    """Return the GitHub 'latest release' JSON, or None on any error."""
    url = f"https://api.github.com/repos/{repo}/releases/latest"
    try:
        resp = httpx.get(
            url,
            timeout=5.0,
            headers={"Accept": "application/vnd.github+json"},
        )
        if resp.status_code != 200:
            return None
        data = resp.json()
        return data if isinstance(data, dict) else None
    except (httpx.HTTPError, ValueError):
        return None


def check_for_update(current: str | None = None, repo: str | None = None) -> UpdateInfo:
    current = current or __version__
    data = fetch_latest_release(repo or _repo())
    if data is None:
        return UpdateInfo(current=current, latest=None, update_available=False, url=None)

    tag = str(data.get("tag_name") or "").lstrip("vV")
    url = data.get("html_url")
    available = bool(tag) and is_newer(tag, current)
    return UpdateInfo(
        current=current,
        latest=tag or None,
        update_available=available,
        url=str(url) if url else None,
    )
