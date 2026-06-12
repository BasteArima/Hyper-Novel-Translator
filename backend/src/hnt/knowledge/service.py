"""CRUD for glossary entries and knowledge-base entities (project DB)."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session, sessionmaker

from hnt.db.project_models import EntityType, GlossaryEntry, KnowledgeEntity


class NotFoundError(Exception):
    """No row with the given id in the open project."""


@dataclass(frozen=True)
class GlossaryView:
    id: int
    source: str
    target: str
    keep_original: bool
    category: str
    note: str | None


@dataclass(frozen=True)
class EntityView:
    id: int
    entity_type: str
    name: str
    aliases: list[str]
    description: str | None
    frequency: int
    approved: bool


def _g_view(row: GlossaryEntry) -> GlossaryView:
    return GlossaryView(
        id=row.id,
        source=row.source,
        target=row.target,
        keep_original=row.keep_original,
        category=row.category,
        note=row.note,
    )


def _e_view(row: KnowledgeEntity) -> EntityView:
    return EntityView(
        id=row.id,
        entity_type=row.entity_type,
        name=row.name,
        aliases=list(row.aliases),
        description=row.description,
        frequency=row.frequency,
        approved=row.approved,
    )


# --------------------------------------------------------------------------
# Glossary
# --------------------------------------------------------------------------
def list_glossary(maker: sessionmaker[Session]) -> list[GlossaryView]:
    with maker() as session:
        rows = session.query(GlossaryEntry).order_by(GlossaryEntry.source).all()
        return [_g_view(r) for r in rows]


def add_glossary(
    maker: sessionmaker[Session],
    *,
    source: str,
    target: str = "",
    keep_original: bool = False,
    category: str = EntityType.TERM.value,
    note: str | None = None,
) -> GlossaryView:
    with maker.begin() as session:
        row = GlossaryEntry(
            source=source,
            target=target,
            keep_original=keep_original,
            category=category,
            note=note,
        )
        session.add(row)
        session.flush()
        return _g_view(row)


def update_glossary(
    maker: sessionmaker[Session],
    entry_id: int,
    *,
    target: str | None = None,
    keep_original: bool | None = None,
    note: str | None = None,
) -> GlossaryView:
    with maker.begin() as session:
        row = session.get(GlossaryEntry, entry_id)
        if row is None:
            raise NotFoundError(str(entry_id))
        if target is not None:
            row.target = target
        if keep_original is not None:
            row.keep_original = keep_original
        if note is not None:
            row.note = note
        session.flush()
        return _g_view(row)


def delete_glossary(maker: sessionmaker[Session], entry_id: int) -> None:
    with maker.begin() as session:
        row = session.get(GlossaryEntry, entry_id)
        if row is None:
            raise NotFoundError(str(entry_id))
        session.delete(row)


def upsert_glossary(
    maker: sessionmaker[Session],
    *,
    source: str,
    target: str = "",
    keep_original: bool = False,
    category: str = EntityType.TERM.value,
    note: str | None = None,
) -> tuple[GlossaryView, bool]:
    """Insert or update by (source, category). Returns (view, created)."""
    with maker.begin() as session:
        row = session.query(GlossaryEntry).filter_by(source=source, category=category).one_or_none()
        created = row is None
        if row is None:
            row = GlossaryEntry(source=source, category=category)
            session.add(row)
        row.target = target
        row.keep_original = keep_original
        row.note = note
        session.flush()
        return _g_view(row), created


# --------------------------------------------------------------------------
# Knowledge entities
# --------------------------------------------------------------------------
def list_entities(maker: sessionmaker[Session]) -> list[EntityView]:
    with maker() as session:
        rows = (
            session.query(KnowledgeEntity)
            .order_by(KnowledgeEntity.frequency.desc(), KnowledgeEntity.name)
            .all()
        )
        return [_e_view(r) for r in rows]


def add_entity(
    maker: sessionmaker[Session],
    *,
    entity_type: str,
    name: str,
    aliases: list[str] | None = None,
    description: str | None = None,
    frequency: int = 0,
    approved: bool = False,
) -> EntityView:
    with maker.begin() as session:
        row = KnowledgeEntity(
            entity_type=entity_type,
            name=name,
            aliases=aliases or [],
            description=description,
            frequency=frequency,
            approved=approved,
        )
        session.add(row)
        session.flush()
        return _e_view(row)


def set_entity_approved(maker: sessionmaker[Session], entity_id: int, approved: bool) -> EntityView:
    with maker.begin() as session:
        row = session.get(KnowledgeEntity, entity_id)
        if row is None:
            raise NotFoundError(str(entity_id))
        row.approved = approved
        session.flush()
        return _e_view(row)


def delete_entity(maker: sessionmaker[Session], entity_id: int) -> None:
    with maker.begin() as session:
        row = session.get(KnowledgeEntity, entity_id)
        if row is None:
            raise NotFoundError(str(entity_id))
        session.delete(row)
