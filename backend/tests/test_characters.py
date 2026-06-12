"""Tests for character cards: migration, CRUD, and seeding from entities."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import inspect, text

from hnt.characters import service
from hnt.characters.service import NotFoundError
from hnt.db.engine import create_project_db, project_sessionmaker
from hnt.db.project_migrate import migrate_project_db
from hnt.knowledge import service as knowledge


def test_migration_adds_character_table(tmp_path: Path) -> None:
    engine = create_project_db(tmp_path / "b.hnt")
    with engine.begin() as conn:
        conn.execute(text("PRAGMA user_version = 4"))
    migrate_project_db(engine)
    assert "character_card" in set(inspect(engine).get_table_names())


def test_character_crud(tmp_path: Path) -> None:
    maker = project_sessionmaker(create_project_db(tmp_path / "b.hnt"))
    card = service.add_character(
        maker, name="Mara", aliases=["the girl"], gender="female", speech="terse, poetic"
    )
    assert card.speech == "terse, poetic"

    updated = service.update_character(maker, card.id, personality="stubborn", age="19")
    assert updated.personality == "stubborn"
    assert updated.age == "19"
    assert updated.aliases == ["the girl"]

    assert [c.name for c in service.list_characters(maker)] == ["Mara"]

    service.delete_character(maker, card.id)
    assert service.list_characters(maker) == []
    with pytest.raises(NotFoundError):
        service.delete_character(maker, card.id)


def test_seed_from_entities(tmp_path: Path) -> None:
    maker = project_sessionmaker(create_project_db(tmp_path / "b.hnt"))
    knowledge.add_entity(maker, entity_type="character", name="Mara", aliases=["the girl"])
    knowledge.add_entity(maker, entity_type="character", name="Dren")
    knowledge.add_entity(maker, entity_type="place", name="Acme")  # not a character

    assert service.seed_from_entities(maker) == 2
    names = {c.name for c in service.list_characters(maker)}
    assert names == {"Mara", "Dren"}
    # Running again creates nothing new.
    assert service.seed_from_entities(maker) == 0
