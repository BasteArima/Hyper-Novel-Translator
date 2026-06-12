"""Forward-migration for project (``.hnt``) databases across schema versions.

Project files are plain SQLite created from the models, versioned via
``PRAGMA user_version``. When an older file is opened we add any missing tables
(``create_all``) and any missing columns (idempotent ``ALTER TABLE ADD COLUMN``),
then stamp the current version.
"""

from __future__ import annotations

from sqlalchemy import Engine, inspect, text

from hnt.db.base import ProjectBase
from hnt.db.project_models import PROJECT_SCHEMA_VERSION


class ProjectSchemaTooNewError(Exception):
    """The project file was created by a newer app version than this one."""


# Columns introduced on pre-existing tables since v1, added if missing.
_ADDED_COLUMNS: dict[str, list[tuple[str, str]]] = {
    "project": [
        ("author", "VARCHAR(300)"),
        ("description", "TEXT"),
        ("translation_mode", "VARCHAR(20) DEFAULT 'literary'"),
        ("style_params", "JSON"),
        ("style_profile", "JSON"),
        ("default_provider_id", "INTEGER"),
        ("default_model", "VARCHAR(200)"),
    ],
    "chapter": [("summary", "TEXT")],
    "segment": [
        ("source_hash", "VARCHAR(64) DEFAULT ''"),
        ("char_count", "INTEGER DEFAULT 0"),
        ("source_tokens", "INTEGER"),
        ("status", "VARCHAR(20) DEFAULT 'untranslated'"),
    ],
    "translation": [
        ("prompt_tokens", "INTEGER"),
        ("completion_tokens", "INTEGER"),
        ("cost", "FLOAT DEFAULT 0.0"),
        ("run_id", "INTEGER"),
    ],
    "knowledge_entity": [
        ("proposed_target", "VARCHAR(500) DEFAULT ''"),
    ],
}


def _user_version(engine: Engine) -> int:
    with engine.connect() as conn:
        return int(conn.execute(text("PRAGMA user_version")).scalar_one())


def migrate_project_db(engine: Engine) -> int:
    """Upgrade a project DB to the current schema version. Returns the new version."""
    version = _user_version(engine)
    if version == PROJECT_SCHEMA_VERSION:
        return version
    if version > PROJECT_SCHEMA_VERSION:
        raise ProjectSchemaTooNewError(
            f"Project schema v{version} is newer than supported v{PROJECT_SCHEMA_VERSION}"
        )

    # Add any tables introduced since the file was created.
    ProjectBase.metadata.create_all(engine)

    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    with engine.begin() as conn:
        for table, columns in _ADDED_COLUMNS.items():
            if table not in tables:
                continue
            existing = {col["name"] for col in inspector.get_columns(table)}
            for name, ddl in columns:
                if name not in existing:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))
        conn.execute(text(f"PRAGMA user_version = {PROJECT_SCHEMA_VERSION}"))
    return PROJECT_SCHEMA_VERSION
