"""Translation version history: list snapshots and roll back to one (Stage 6.1)."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session, sessionmaker

from hnt.content.service import SegmentNotFoundError, SegmentView, save_translation
from hnt.db.project_models import Translation, Version


class VersionNotFoundError(Exception):
    """No version with the given number for this segment's translation."""


@dataclass(frozen=True)
class VersionView:
    version_no: int
    content: str
    note: str | None
    created_at: str


def _current_translation(session: Session, segment_id: int) -> Translation | None:
    return (
        session.query(Translation)
        .filter(Translation.segment_id == segment_id, Translation.is_current.is_(True))
        .one_or_none()
    )


def list_versions(maker: sessionmaker[Session], segment_id: int) -> list[VersionView]:
    """History snapshots for a segment's current translation, newest first."""
    with maker() as session:
        current = _current_translation(session, segment_id)
        if current is None:
            return []
        rows = (
            session.query(Version)
            .filter(Version.translation_id == current.id)
            .order_by(Version.version_no.desc())
            .all()
        )
        return [
            VersionView(
                version_no=r.version_no,
                content=r.content,
                note=r.note,
                created_at=r.created_at.isoformat(),
            )
            for r in rows
        ]


def restore_version(maker: sessionmaker[Session], segment_id: int, version_no: int) -> SegmentView:
    """Roll the current translation back to a past version.

    The present text is snapshotted first (via ``save_translation``), so a restore is
    itself undoable.
    """
    with maker() as session:
        current = _current_translation(session, segment_id)
        if current is None:
            raise SegmentNotFoundError(str(segment_id))
        version = (
            session.query(Version)
            .filter(Version.translation_id == current.id, Version.version_no == version_no)
            .one_or_none()
        )
        if version is None:
            raise VersionNotFoundError(str(version_no))
        content = version.content
    return save_translation(maker, segment_id, content)
