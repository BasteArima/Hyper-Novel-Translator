"""In-memory manager for the currently open project.

The desktop app is single-user, so the backend keeps one *active* project at a
time. Project files themselves are independent SQLite databases on disk.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from pathlib import Path

from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from hnt import backup
from hnt.db.engine import create_project_db, open_project_db, project_sessionmaker
from hnt.db.project_migrate import ProjectSchemaTooNewError, migrate_project_db
from hnt.db.project_models import Project
from hnt.logging import get_logger
from hnt.projects import recent, sync
from hnt.projects.schemas import PROJECT_SUFFIX, ProjectCreate, ProjectInfo

log = get_logger("hnt.projects")


class ProjectError(Exception):
    """Base class for project lifecycle errors."""


class ProjectExistsError(ProjectError):
    """A new project was requested at a path that already exists."""


class ProjectNotFoundError(ProjectError):
    """An existing project was requested but the file is missing."""


class InvalidProjectError(ProjectError):
    """The file is not a valid project (no project row)."""


class NoProjectOpenError(ProjectError):
    """An operation required an open project but none is active."""


@dataclass
class OpenProject:
    path: Path
    engine: Engine
    sessionmaker: sessionmaker[Session]
    info: ProjectInfo


class ProjectManager:
    """Tracks the single active project for the running app instance."""

    def __init__(self) -> None:
        self._current: OpenProject | None = None
        self._foreign_lock: sync.LockInfo | None = None

    @property
    def current(self) -> ProjectInfo | None:
        return self._current.info if self._current else None

    @property
    def foreign_lock(self) -> sync.LockInfo | None:
        """A lock from another machine seen when the current project was opened."""
        return self._foreign_lock if self._current else None

    def require_current(self) -> OpenProject:
        if self._current is None:
            raise NoProjectOpenError("No project is currently open")
        return self._current

    def create(self, data: ProjectCreate) -> ProjectInfo:
        path = Path(data.path)
        if path.suffix != PROJECT_SUFFIX:
            path = path.with_suffix(PROJECT_SUFFIX)
        if path.exists():
            raise ProjectExistsError(str(path))
        path.parent.mkdir(parents=True, exist_ok=True)

        engine = create_project_db(path)
        maker = project_sessionmaker(engine)
        with maker.begin() as session:
            session.add(
                Project(
                    title=data.title,
                    source_lang=data.source_lang,
                    target_lang=data.target_lang,
                )
            )
        return self._activate(path, engine, maker)

    def open(self, path_str: str) -> ProjectInfo:
        path = Path(path_str)
        if not path.exists():
            raise ProjectNotFoundError(str(path))

        if not backup.integrity_ok(path):
            log.warning("project.integrity_failed", path=str(path))
            if backup.restore_latest(path):
                log.info("project.restored_from_backup", path=str(path))
            else:
                raise InvalidProjectError(f"Corrupted project and no backup: {path}")

        engine = open_project_db(path)
        try:
            migrate_project_db(engine)
        except ProjectSchemaTooNewError as exc:
            engine.dispose()
            raise InvalidProjectError(str(exc)) from exc
        maker = project_sessionmaker(engine)
        info = self._activate(path, engine, maker)

        # Snapshot the prior state on each open (best-effort).
        try:
            backup.create_backup(path)
        except Exception as exc:  # noqa: BLE001 — backup must never block opening
            log.warning("project.backup_failed", path=str(path), error=str(exc))
        return info

    def close(self) -> None:
        if self._current is not None:
            sync.clear_lock(self._current.path)
            self._current.engine.dispose()
            self._current = None
            self._foreign_lock = None

    def _activate(self, path: Path, engine: Engine, maker: sessionmaker[Session]) -> ProjectInfo:
        with maker() as session:
            project = session.query(Project).first()
            if project is None:
                engine.dispose()
                raise InvalidProjectError(str(path))
            info = ProjectInfo(
                path=str(path),
                title=project.title,
                source_lang=project.source_lang,
                target_lang=project.target_lang,
                created_at=project.created_at,
                updated_at=project.updated_at,
            )
        self.close()
        # A fresh lock from another machine means the book may be open elsewhere.
        self._foreign_lock = sync.detect_foreign_lock(path)
        sync.write_lock(path)
        self._current = OpenProject(path=path, engine=engine, sessionmaker=maker, info=info)
        recent.record_recent(path, info.title)
        return info


@cache
def get_project_manager() -> ProjectManager:
    return ProjectManager()
