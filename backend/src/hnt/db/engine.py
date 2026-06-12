"""Engine and session factories for the app and project databases."""

from __future__ import annotations

from functools import cache
from pathlib import Path

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from hnt.db.base import ProjectBase
from hnt.db.project_models import PROJECT_SCHEMA_VERSION
from hnt.paths import app_db_path


def _sqlite_url(path: Path) -> str:
    return f"sqlite:///{path}"


@event.listens_for(Engine, "connect")
def _set_sqlite_pragmas(dbapi_conn: object, _record: object) -> None:
    """Apply durability/integrity pragmas on every SQLite connection.

    WAL gives crash-safe writes and lets a backup reader run alongside the app;
    ``synchronous=NORMAL`` is the recommended safe pairing with WAL.
    """
    cursor = dbapi_conn.cursor()  # type: ignore[attr-defined]
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA synchronous=NORMAL")
    cursor.close()


def make_engine(path: Path, *, echo: bool = False) -> Engine:
    """Create a SQLite engine for the database at ``path``."""
    return create_engine(_sqlite_url(path), echo=echo, future=True)


# --------------------------------------------------------------------------
# App database
# --------------------------------------------------------------------------
@cache
def get_app_engine() -> Engine:
    return make_engine(app_db_path())


@cache
def get_app_sessionmaker() -> sessionmaker[Session]:
    return sessionmaker(bind=get_app_engine(), expire_on_commit=False)


# --------------------------------------------------------------------------
# Project databases (.hnt files)
# --------------------------------------------------------------------------
def create_project_db(path: Path) -> Engine:
    """Create a fresh project database file with the current schema."""
    engine = make_engine(path)
    ProjectBase.metadata.create_all(engine)
    with engine.begin() as conn:
        conn.execute(text(f"PRAGMA user_version = {PROJECT_SCHEMA_VERSION}"))
    return engine


def open_project_db(path: Path) -> Engine:
    """Open an existing project database file."""
    if not path.exists():
        raise FileNotFoundError(path)
    return make_engine(path)


def project_schema_version(engine: Engine) -> int:
    """Read the ``PRAGMA user_version`` schema marker of a project DB."""
    with engine.connect() as conn:
        return int(conn.execute(text("PRAGMA user_version")).scalar_one())


def project_sessionmaker(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False)
