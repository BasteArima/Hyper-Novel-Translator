"""Character-card endpoints: CRUD + seed from extracted character entities."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, ConfigDict

from hnt.characters import service
from hnt.characters.service import NotFoundError
from hnt.projects.manager import NoProjectOpenError, OpenProject, get_project_manager

router = APIRouter(prefix="/characters", tags=["characters"])


def _project() -> OpenProject:
    try:
        return get_project_manager().require_current()
    except NoProjectOpenError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No project open") from exc


class CharacterModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    aliases: list[str]
    gender: str | None
    age: str | None
    speech: str | None
    personality: str | None
    notes: str | None


class CharacterCreate(BaseModel):
    name: str
    aliases: list[str] = []
    gender: str | None = None
    age: str | None = None
    speech: str | None = None
    personality: str | None = None
    notes: str | None = None


class CharacterUpdate(BaseModel):
    name: str | None = None
    aliases: list[str] | None = None
    gender: str | None = None
    age: str | None = None
    speech: str | None = None
    personality: str | None = None
    notes: str | None = None


@router.get("", response_model=list[CharacterModel])
async def list_characters() -> list[CharacterModel]:
    return [
        CharacterModel.model_validate(c) for c in service.list_characters(_project().sessionmaker)
    ]


@router.post("", response_model=CharacterModel, status_code=status.HTTP_201_CREATED)
async def create_character(data: CharacterCreate) -> CharacterModel:
    view = service.add_character(
        _project().sessionmaker,
        name=data.name,
        aliases=data.aliases,
        gender=data.gender,
        age=data.age,
        speech=data.speech,
        personality=data.personality,
        notes=data.notes,
    )
    return CharacterModel.model_validate(view)


@router.put("/{card_id}", response_model=CharacterModel)
async def update_character(card_id: int, data: CharacterUpdate) -> CharacterModel:
    try:
        view = service.update_character(
            _project().sessionmaker,
            card_id,
            name=data.name,
            aliases=data.aliases,
            gender=data.gender,
            age=data.age,
            speech=data.speech,
            personality=data.personality,
            notes=data.notes,
        )
    except NotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Character not found") from exc
    return CharacterModel.model_validate(view)


@router.delete("/{card_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_character(card_id: int) -> None:
    try:
        service.delete_character(_project().sessionmaker, card_id)
    except NotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Character not found") from exc


@router.post("/seed")
async def seed_characters() -> dict[str, int]:
    return {"created": service.seed_from_entities(_project().sessionmaker)}
