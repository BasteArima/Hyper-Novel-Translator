"""Search & replace endpoints (Stage 6.4)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from hnt.projects.manager import NoProjectOpenError, OpenProject, get_project_manager
from hnt.search import service
from hnt.search.morphology import is_available as morphology_available

router = APIRouter(prefix="/search", tags=["search"])


def _project() -> OpenProject:
    try:
        return get_project_manager().require_current()
    except NoProjectOpenError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No project open") from exc


class SearchRequest(BaseModel):
    query: str
    case_sensitive: bool = False
    whole_word: bool = False
    use_morphology: bool = False


class MatchModel(BaseModel):
    segment_id: int
    chapter_id: int
    chapter_title: str | None
    segment_position: int
    count: int
    excerpt: str


class ReplaceRequest(BaseModel):
    query: str
    replacement: str
    case_sensitive: bool = False
    whole_word: bool = False


class ReplaceResult(BaseModel):
    segments: int
    occurrences: int


@router.get("/capabilities")
async def capabilities() -> dict[str, bool]:
    return {"morphology": morphology_available()}


@router.post("", response_model=list[MatchModel])
async def run_search(data: SearchRequest) -> list[MatchModel]:
    matches = service.search(
        _project().sessionmaker,
        data.query,
        case_sensitive=data.case_sensitive,
        whole_word=data.whole_word,
        use_morphology=data.use_morphology,
    )
    return [MatchModel(**vars(m)) for m in matches]


@router.post("/replace", response_model=ReplaceResult)
async def run_replace(data: ReplaceRequest) -> ReplaceResult:
    segments, occurrences = service.replace_all(
        _project().sessionmaker,
        data.query,
        data.replacement,
        case_sensitive=data.case_sensitive,
        whole_word=data.whole_word,
    )
    return ReplaceResult(segments=segments, occurrences=occurrences)
