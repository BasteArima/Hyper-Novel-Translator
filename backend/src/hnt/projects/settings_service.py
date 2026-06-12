"""Read/update a project's translation settings (mode, style params, defaults)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session, sessionmaker

from hnt.db.project_models import Project


class NoProjectRowError(Exception):
    """The project DB has no project row (corrupt project)."""


@dataclass(frozen=True)
class ProjectSettings:
    translation_mode: str
    style_params: dict[str, Any]
    default_provider_id: int | None
    default_model: str | None


def _row(session: Session) -> Project:
    project = session.query(Project).first()
    if project is None:
        raise NoProjectRowError("project")
    return project


def _to_settings(project: Project) -> ProjectSettings:
    return ProjectSettings(
        translation_mode=project.translation_mode,
        style_params=dict(project.style_params),
        default_provider_id=project.default_provider_id,
        default_model=project.default_model,
    )


def get_settings(maker: sessionmaker[Session]) -> ProjectSettings:
    with maker() as session:
        return _to_settings(_row(session))


def update_settings(
    maker: sessionmaker[Session],
    *,
    translation_mode: str | None = None,
    style_params: dict[str, Any] | None = None,
    default_provider_id: int | None = None,
    default_model: str | None = None,
) -> ProjectSettings:
    with maker.begin() as session:
        project = _row(session)
        if translation_mode is not None:
            project.translation_mode = translation_mode
        if style_params is not None:
            # Merge so partial slider updates don't wipe the rest.
            merged = dict(project.style_params)
            merged.update(style_params)
            project.style_params = merged
        if default_provider_id is not None:
            project.default_provider_id = default_provider_id
        if default_model is not None:
            project.default_model = default_model
        session.flush()
        return _to_settings(project)
