"""Tests for the GitHub-release update check (Stage 7.6)."""

from __future__ import annotations

import pytest

from hnt import update


def test_is_newer() -> None:
    assert update.is_newer("1.2.0", "1.1.9")
    assert update.is_newer("0.0.2", "0.0.1")
    assert not update.is_newer("1.0.0", "1.0.0")
    assert not update.is_newer("0.9.0", "1.0.0")


def test_check_reports_available(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        update,
        "fetch_latest_release",
        lambda repo: {"tag_name": "v9.9.9", "html_url": "https://example/releases/9.9.9"},
    )
    info = update.check_for_update(current="0.0.1")
    assert info.update_available is True
    assert info.latest == "9.9.9"
    assert info.url == "https://example/releases/9.9.9"


def test_check_no_update_when_same(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(update, "fetch_latest_release", lambda repo: {"tag_name": "0.0.1"})
    info = update.check_for_update(current="0.0.1")
    assert info.update_available is False
    assert info.latest == "0.0.1"


def test_check_handles_network_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(update, "fetch_latest_release", lambda repo: None)
    info = update.check_for_update(current="0.0.1")
    assert info.update_available is False
    assert info.latest is None
    assert info.url is None
