"""Update-check endpoint (Stage 7.6)."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from hnt import update

router = APIRouter(prefix="/update", tags=["update"])


class UpdateInfoModel(BaseModel):
    current: str
    latest: str | None
    update_available: bool
    url: str | None


@router.get("/check", response_model=UpdateInfoModel)
async def check() -> UpdateInfoModel:
    info = update.check_for_update()
    return UpdateInfoModel(**vars(info))
