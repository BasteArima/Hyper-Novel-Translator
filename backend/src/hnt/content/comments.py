"""CRUD for per-segment translator comments (Stage 6.3)."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import func
from sqlalchemy.orm import Session, sessionmaker

from hnt.db.project_models import Comment


class CommentNotFoundError(Exception):
    """No comment with the given id in the open project."""


@dataclass(frozen=True)
class CommentView:
    id: int
    segment_id: int
    body: str
    resolved: bool
    created_at: str


def _view(row: Comment) -> CommentView:
    return CommentView(
        id=row.id,
        segment_id=row.segment_id,
        body=row.body,
        resolved=row.resolved,
        created_at=row.created_at.isoformat(),
    )


def list_comments(maker: sessionmaker[Session], segment_id: int) -> list[CommentView]:
    with maker() as session:
        rows = (
            session.query(Comment)
            .filter(Comment.segment_id == segment_id)
            .order_by(Comment.id)
            .all()
        )
        return [_view(r) for r in rows]


def comment_counts(maker: sessionmaker[Session], segment_ids: list[int]) -> dict[int, int]:
    """Number of comments per segment, for the given ids (badge counts)."""
    if not segment_ids:
        return {}
    with maker() as session:
        rows = (
            session.query(Comment.segment_id, func.count(Comment.id))
            .filter(Comment.segment_id.in_(segment_ids))
            .group_by(Comment.segment_id)
            .all()
        )
        counts: dict[int, int] = {row[0]: row[1] for row in rows}
        return counts


def add_comment(maker: sessionmaker[Session], segment_id: int, body: str) -> CommentView:
    with maker.begin() as session:
        row = Comment(segment_id=segment_id, body=body)
        session.add(row)
        session.flush()
        return _view(row)


def update_comment(
    maker: sessionmaker[Session],
    comment_id: int,
    *,
    body: str | None = None,
    resolved: bool | None = None,
) -> CommentView:
    with maker.begin() as session:
        row = session.get(Comment, comment_id)
        if row is None:
            raise CommentNotFoundError(str(comment_id))
        if body is not None:
            row.body = body
        if resolved is not None:
            row.resolved = resolved
        session.flush()
        return _view(row)


def delete_comment(maker: sessionmaker[Session], comment_id: int) -> None:
    with maker.begin() as session:
        row = session.get(Comment, comment_id)
        if row is None:
            raise CommentNotFoundError(str(comment_id))
        session.delete(row)
