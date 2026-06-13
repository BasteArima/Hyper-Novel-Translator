"""Project backup, integrity checking, and recovery.

Backups are consistent SQLite snapshots (via the online backup API, so they are
safe to take while the project is open in WAL mode) stored in a sibling
``<name>.backups`` directory next to the project file, with rotation.
"""

from __future__ import annotations

import shutil
import sqlite3
from pathlib import Path

from hnt.db.base import utcnow

DEFAULT_KEEP = 10
_SIDE_CARS = ("-wal", "-shm")


def backups_dir(project_path: Path) -> Path:
    directory = project_path.parent / f"{project_path.stem}.backups"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def list_backups(project_path: Path) -> list[Path]:
    """Return existing backups, oldest first."""
    return sorted(backups_dir(project_path).glob(f"{project_path.stem}-*.hnt"))


def integrity_ok(db_path: Path) -> bool:
    """Run ``PRAGMA integrity_check`` against a SQLite file."""
    if not db_path.exists():
        return False
    try:
        conn = sqlite3.connect(str(db_path))
    except sqlite3.Error:
        return False
    try:
        row = conn.execute("PRAGMA integrity_check").fetchone()
        return row is not None and row[0] == "ok"
    except sqlite3.DatabaseError:
        return False
    finally:
        conn.close()


def create_backup(project_path: Path, keep: int = DEFAULT_KEEP) -> Path:
    """Take a consistent snapshot of the project and rotate old backups."""
    timestamp = utcnow().strftime("%Y%m%d-%H%M%S-%f")
    dest = backups_dir(project_path) / f"{project_path.stem}-{timestamp}.hnt"

    source = sqlite3.connect(str(project_path))
    try:
        target = sqlite3.connect(str(dest))
        try:
            source.backup(target)
        finally:
            target.close()
    finally:
        source.close()

    _rotate(project_path, keep)
    return dest


def _rotate(project_path: Path, keep: int) -> None:
    backups = list_backups(project_path)
    for stale in backups[: max(0, len(backups) - keep)]:
        stale.unlink(missing_ok=True)


def _restore_file(project_path: Path, source: Path) -> bool:
    # Drop stale WAL side-cars so they can't corrupt the restored main file.
    for suffix in _SIDE_CARS:
        Path(str(project_path) + suffix).unlink(missing_ok=True)
    shutil.copy2(source, project_path)
    return integrity_ok(project_path)


def restore_latest(project_path: Path) -> bool:
    """Replace the project file with the most recent backup. Returns success."""
    backups = list_backups(project_path)
    if not backups:
        return False
    return _restore_file(project_path, backups[-1])


class BackupNotFoundError(Exception):
    """The requested backup file is missing or not a backup of this project."""


def restore_from(project_path: Path, backup_path: Path) -> bool:
    """Replace the project file with a specific backup (must belong to this project)."""
    valid = {p.resolve() for p in list_backups(project_path)}
    if backup_path.resolve() not in valid:
        raise BackupNotFoundError(str(backup_path))
    return _restore_file(project_path, backup_path)
