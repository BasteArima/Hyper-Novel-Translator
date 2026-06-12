"""Style Analyzer endpoints: run analysis (LLM) and read the stored profile."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from hnt.db.project_models import Project
from hnt.projects.manager import NoProjectOpenError, OpenProject, get_project_manager
from hnt.providers.llm.factory import build_provider
from hnt.providers.service import ProviderNotFoundError, get_provider_secret
from hnt.style.analyzer import analyze_style

router = APIRouter(prefix="/style", tags=["style"])


def _project() -> OpenProject:
    try:
        return get_project_manager().require_current()
    except NoProjectOpenError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No project open") from exc


class AnalyzeRequest(BaseModel):
    provider_id: int
    model: str


class StyleProfile(BaseModel):
    summary: str | None = None


@router.get("", response_model=StyleProfile)
async def get_profile() -> StyleProfile:
    project = _project()
    with project.sessionmaker() as session:
        row = session.query(Project).first()
        summary = row.style_profile.get("summary") if row else None
    return StyleProfile(summary=summary if isinstance(summary, str) else None)


@router.post("/analyze", response_model=StyleProfile)
async def analyze(data: AnalyzeRequest) -> StyleProfile:
    project = _project()
    try:
        info, secret = get_provider_secret(data.provider_id)
    except ProviderNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Provider not found") from exc
    provider = build_provider(info.provider_type, api_key=secret, base_url=info.base_url)
    profile = await analyze_style(maker=project.sessionmaker, provider=provider, model=data.model)
    return StyleProfile(summary=profile.get("summary"))
