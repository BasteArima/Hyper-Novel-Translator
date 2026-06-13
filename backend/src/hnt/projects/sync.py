"""Sidecar lock for projects kept in a synced folder (Dropbox/Drive/OneDrive).

When a project is opened we drop a ``<name>.hnt.lock`` next to it recording this
machine and time. If, on opening, a *fresh* lock from a different machine is already
present, we surface it so the user knows the book may be open elsewhere and edits could
conflict. The lock is advisory (a warning, not a hard block) and is removed on close;
a crash leaves a lock that is ignored once it goes stale.
"""

from __future__ import annotations

import contextlib
import json
import os
import socket
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from hnt.db.base import utcnow

# A lock older than this is considered abandoned (e.g. the app crashed).
STALE_AFTER_SECONDS = 12 * 3600


@dataclass(frozen=True)
class LockInfo:
    host: str
    pid: int
    opened_at: str


def lock_path(project_path: Path) -> Path:
    return Path(str(project_path) + ".lock")


def current_identity() -> tuple[str, int]:
    return socket.gethostname(), os.getpid()


def read_lock(project_path: Path) -> LockInfo | None:
    path = lock_path(project_path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return LockInfo(
            host=str(data["host"]), pid=int(data["pid"]), opened_at=str(data["opened_at"])
        )
    except (OSError, ValueError, KeyError):
        return None


def write_lock(project_path: Path) -> None:
    host, pid = current_identity()
    payload = {"host": host, "pid": pid, "opened_at": utcnow().isoformat()}
    with contextlib.suppress(OSError):
        lock_path(project_path).write_text(json.dumps(payload), encoding="utf-8")


def clear_lock(project_path: Path) -> None:
    with contextlib.suppress(OSError):
        lock_path(project_path).unlink(missing_ok=True)


def is_stale(info: LockInfo) -> bool:
    try:
        opened = datetime.fromisoformat(info.opened_at)
    except ValueError:
        return True
    return (utcnow() - opened).total_seconds() > STALE_AFTER_SECONDS


def is_foreign(info: LockInfo) -> bool:
    # Only a *different machine* is a real sync conflict; a stale same-host lock is just
    # a leftover from a previous crashed session and gets harmlessly overwritten.
    host, _pid = current_identity()
    return info.host != host


def detect_foreign_lock(project_path: Path) -> LockInfo | None:
    """A fresh lock from another machine, if any (else None)."""
    info = read_lock(project_path)
    if info is None or is_stale(info) or not is_foreign(info):
        return None
    return info
