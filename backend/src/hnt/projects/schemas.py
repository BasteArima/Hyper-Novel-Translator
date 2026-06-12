"""Pydantic request/response models for project endpoints."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

PROJECT_SUFFIX = ".hnt"


class ProjectCreate(BaseModel):
    path: str = Field(description="Absolute path to the .hnt file to create")
    title: str
    source_lang: str = Field(description="Source language code, e.g. 'en'")
    target_lang: str = Field(description="Target language code, e.g. 'ru'")


class ProjectOpen(BaseModel):
    path: str


class ProjectInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    path: str
    title: str
    source_lang: str
    target_lang: str
    created_at: datetime
    updated_at: datetime


class RecentProjectInfo(BaseModel):
    path: str
    title: str | None
    last_opened: datetime
