"""Read chapter segments with their current translation; save manual edits."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import func
from sqlalchemy.orm import Session, sessionmaker

from hnt.db.project_models import (
    Segment,
    SegmentStatus,
    Translation,
    Version,
)


class SegmentNotFoundError(Exception):
    """No segment with the given id exists in the open project."""


@dataclass(frozen=True)
class SegmentView:
    id: int
    position: int
    kind: str
    source_text: str
    status: str
    translation: str | None
    translation_id: int | None


def chapter_segments(maker: sessionmaker[Session], chapter_id: int) -> list[SegmentView]:
    with maker() as session:
        segments = (
            session.query(Segment)
            .filter(Segment.chapter_id == chapter_id)
            .order_by(Segment.position)
            .all()
        )
        current = {
            t.segment_id: t
            for t in session.query(Translation).filter(
                Translation.segment_id.in_([s.id for s in segments]),
                Translation.is_current.is_(True),
            )
        }
        views: list[SegmentView] = []
        for seg in segments:
            tr = current.get(seg.id)
            views.append(
                SegmentView(
                    id=seg.id,
                    position=seg.position,
                    kind=seg.kind,
                    source_text=seg.source_text,
                    status=seg.status,
                    translation=tr.content if tr else None,
                    translation_id=tr.id if tr else None,
                )
            )
        return views


def save_translation(maker: sessionmaker[Session], segment_id: int, content: str) -> SegmentView:
    """Persist a manual edit: snapshot the old text as a Version, mark EDITED."""
    with maker.begin() as session:
        segment = session.get(Segment, segment_id)
        if segment is None:
            raise SegmentNotFoundError(str(segment_id))
        current = (
            session.query(Translation)
            .filter(Translation.segment_id == segment_id, Translation.is_current.is_(True))
            .one_or_none()
        )
        if current is None:
            current = Translation(segment_id=segment_id, is_current=True)
            session.add(current)
        elif current.content and current.content != content:
            next_no = (
                session.query(func.coalesce(func.max(Version.version_no), 0))
                .filter(Version.translation_id == current.id)
                .scalar()
            ) + 1
            session.add(
                Version(translation_id=current.id, version_no=next_no, content=current.content)
            )
        current.content = content
        segment.status = SegmentStatus.EDITED.value
        session.flush()
        return SegmentView(
            id=segment.id,
            position=segment.position,
            kind=segment.kind,
            source_text=segment.source_text,
            status=segment.status,
            translation=current.content,
            translation_id=current.id,
        )
