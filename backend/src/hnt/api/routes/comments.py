"""Per-segment comment endpoints (Stage 6.3)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from hnt.content.comments import (
    CommentNotFoundError,
    add_comment,
    delete_comment,
    list_comments,
    update_comment,
)
from hnt.projects.manager import NoProjectOpenError, OpenProject, get_project_manager

router = APIRouter(tags=["comments"])


def _project() -> OpenProject:
    try:
        return get_project_manager().require_current()
    except NoProjectOpenError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No project open") from exc


class CommentModel(BaseModel):
    id: int
    segment_id: int
    body: str
    resolved: bool
    created_at: str


class CommentCreate(BaseModel):
    body: str


class CommentUpdate(BaseModel):
    body: str | None = None
    resolved: bool | None = None


@router.get("/segments/{segment_id}/comments", response_model=list[CommentModel])
async def get_comments(segment_id: int) -> list[CommentModel]:
    return [CommentModel(**vars(c)) for c in list_comments(_project().sessionmaker, segment_id)]


@router.post(
    "/segments/{segment_id}/comments",
    response_model=CommentModel,
    status_code=status.HTTP_201_CREATED,
)
async def post_comment(segment_id: int, data: CommentCreate) -> CommentModel:
    view = add_comment(_project().sessionmaker, segment_id, data.body)
    return CommentModel(**vars(view))


@router.put("/comments/{comment_id}", response_model=CommentModel)
async def put_comment(comment_id: int, data: CommentUpdate) -> CommentModel:
    try:
        view = update_comment(
            _project().sessionmaker, comment_id, body=data.body, resolved=data.resolved
        )
    except CommentNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Comment not found") from exc
    return CommentModel(**vars(view))


@router.delete("/comments/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_comment(comment_id: int) -> None:
    try:
        delete_comment(_project().sessionmaker, comment_id)
    except CommentNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Comment not found") from exc
