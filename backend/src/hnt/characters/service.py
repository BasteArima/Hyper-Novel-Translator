"""CRUD for character cards, plus seeding from extracted character entities."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session, sessionmaker

from hnt.db.project_models import CharacterCard, EntityType, KnowledgeEntity


class NotFoundError(Exception):
    """No character card with the given id."""


@dataclass(frozen=True)
class CharacterView:
    id: int
    name: str
    aliases: list[str]
    gender: str | None
    age: str | None
    speech: str | None
    personality: str | None
    notes: str | None


def _view(row: CharacterCard) -> CharacterView:
    return CharacterView(
        id=row.id,
        name=row.name,
        aliases=list(row.aliases),
        gender=row.gender,
        age=row.age,
        speech=row.speech,
        personality=row.personality,
        notes=row.notes,
    )


def list_characters(maker: sessionmaker[Session]) -> list[CharacterView]:
    with maker() as session:
        rows = session.query(CharacterCard).order_by(CharacterCard.name).all()
        return [_view(r) for r in rows]


def add_character(
    maker: sessionmaker[Session],
    *,
    name: str,
    aliases: list[str] | None = None,
    gender: str | None = None,
    age: str | None = None,
    speech: str | None = None,
    personality: str | None = None,
    notes: str | None = None,
) -> CharacterView:
    with maker.begin() as session:
        row = CharacterCard(
            name=name,
            aliases=aliases or [],
            gender=gender,
            age=age,
            speech=speech,
            personality=personality,
            notes=notes,
        )
        session.add(row)
        session.flush()
        return _view(row)


def update_character(
    maker: sessionmaker[Session],
    card_id: int,
    *,
    name: str | None = None,
    aliases: list[str] | None = None,
    gender: str | None = None,
    age: str | None = None,
    speech: str | None = None,
    personality: str | None = None,
    notes: str | None = None,
) -> CharacterView:
    with maker.begin() as session:
        row = session.get(CharacterCard, card_id)
        if row is None:
            raise NotFoundError(str(card_id))
        if name is not None:
            row.name = name
        if aliases is not None:
            row.aliases = aliases
        if gender is not None:
            row.gender = gender
        if age is not None:
            row.age = age
        if speech is not None:
            row.speech = speech
        if personality is not None:
            row.personality = personality
        if notes is not None:
            row.notes = notes
        session.flush()
        return _view(row)


def delete_character(maker: sessionmaker[Session], card_id: int) -> None:
    with maker.begin() as session:
        row = session.get(CharacterCard, card_id)
        if row is None:
            raise NotFoundError(str(card_id))
        session.delete(row)


def seed_from_entities(maker: sessionmaker[Session]) -> int:
    """Create draft cards from character-type knowledge entities not yet carded."""
    with maker.begin() as session:
        existing = {c.name.lower() for c in session.query(CharacterCard.name).all()}
        entities = (
            session.query(KnowledgeEntity)
            .filter(KnowledgeEntity.entity_type == EntityType.CHARACTER.value)
            .all()
        )
        created = 0
        for entity in entities:
            if entity.name.lower() in existing:
                continue
            session.add(CharacterCard(name=entity.name, aliases=list(entity.aliases)))
            existing.add(entity.name.lower())
            created += 1
        return created
