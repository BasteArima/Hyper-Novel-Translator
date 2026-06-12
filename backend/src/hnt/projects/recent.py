"""Recent-projects bookkeeping in the app database."""

from __future__ import annotations

from pathlib import Path

from hnt.db.app_models import RecentProject
from hnt.db.base import utcnow
from hnt.db.engine import get_app_sessionmaker
from hnt.projects.schemas import RecentProjectInfo


def record_recent(path: Path, title: str | None) -> None:
    """Insert or bump a project in the recent list."""
    sessionmaker = get_app_sessionmaker()
    with sessionmaker.begin() as session:
        row = session.query(RecentProject).filter_by(path=str(path)).one_or_none()
        if row is None:
            session.add(RecentProject(path=str(path), title=title))
        else:
            row.title = title
            row.updated_at = utcnow()


def remove_recent(path: Path) -> None:
    sessionmaker = get_app_sessionmaker()
    with sessionmaker.begin() as session:
        row = session.query(RecentProject).filter_by(path=str(path)).one_or_none()
        if row is not None:
            session.delete(row)


def list_recent(limit: int = 20) -> list[RecentProjectInfo]:
    sessionmaker = get_app_sessionmaker()
    with sessionmaker() as session:
        rows = (
            session.query(RecentProject)
            .order_by(RecentProject.updated_at.desc())
            .limit(limit)
            .all()
        )
        return [
            RecentProjectInfo(path=row.path, title=row.title, last_opened=row.updated_at)
            for row in rows
        ]
