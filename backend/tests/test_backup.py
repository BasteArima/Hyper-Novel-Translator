"""Tests for project backup, integrity checking, and recovery."""

from __future__ import annotations

from pathlib import Path

from hnt.backup import create_backup, integrity_ok, list_backups, restore_latest
from hnt.db.engine import create_project_db, open_project_db, project_sessionmaker
from hnt.db.project_models import Project


def _make_project(path: Path) -> None:
    engine = create_project_db(path)
    maker = project_sessionmaker(engine)
    with maker.begin() as session:
        session.add(Project(title="T", source_lang="en", target_lang="ru"))
    engine.dispose()


def test_integrity_ok_on_fresh_project(tmp_path: Path) -> None:
    path = tmp_path / "b.hnt"
    _make_project(path)
    assert integrity_ok(path)


def test_create_and_rotate(tmp_path: Path) -> None:
    path = tmp_path / "b.hnt"
    _make_project(path)

    for _ in range(3):
        create_backup(path, keep=2)

    backups = list_backups(path)
    assert len(backups) == 2
    assert all(integrity_ok(b) for b in backups)


def test_restore_after_corruption(tmp_path: Path) -> None:
    path = tmp_path / "b.hnt"
    _make_project(path)
    create_backup(path)

    for suffix in ("-wal", "-shm"):
        Path(str(path) + suffix).unlink(missing_ok=True)
    path.write_bytes(b"not a database at all")
    assert not integrity_ok(path)

    assert restore_latest(path)
    assert integrity_ok(path)

    engine = open_project_db(path)
    maker = project_sessionmaker(engine)
    try:
        with maker() as session:
            assert session.query(Project).count() == 1
    finally:
        engine.dispose()
