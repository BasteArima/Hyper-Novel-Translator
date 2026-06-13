"""Tests for the synced-folder conflict lock (Stage 7.4)."""

from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path

from hnt.db.base import utcnow
from hnt.projects import sync


def _write_raw_lock(project_path: Path, host: str, *, age_hours: float = 0.0) -> None:
    opened = (utcnow() - timedelta(hours=age_hours)).isoformat()
    sync.lock_path(project_path).write_text(
        json.dumps({"host": host, "pid": 999, "opened_at": opened}), encoding="utf-8"
    )


def test_own_lock_is_not_foreign(tmp_path: Path) -> None:
    p = tmp_path / "b.hnt"
    sync.write_lock(p)
    assert sync.detect_foreign_lock(p) is None  # same host
    sync.clear_lock(p)
    assert sync.read_lock(p) is None


def test_other_host_lock_is_foreign(tmp_path: Path) -> None:
    p = tmp_path / "b.hnt"
    _write_raw_lock(p, host="OTHER-PC")
    info = sync.detect_foreign_lock(p)
    assert info is not None
    assert info.host == "OTHER-PC"


def test_stale_foreign_lock_ignored(tmp_path: Path) -> None:
    p = tmp_path / "b.hnt"
    _write_raw_lock(p, host="OTHER-PC", age_hours=24)  # older than STALE_AFTER_SECONDS
    assert sync.detect_foreign_lock(p) is None


def test_same_host_stale_lock_ignored(tmp_path: Path) -> None:
    p = tmp_path / "b.hnt"
    host, _pid = sync.current_identity()
    _write_raw_lock(p, host=host, age_hours=0)  # leftover from a crashed local session
    assert sync.detect_foreign_lock(p) is None
