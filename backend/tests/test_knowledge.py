"""Tests for the knowledge base / glossary schema, migration, and CRUD."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import inspect, text

from hnt.db.engine import create_project_db, open_project_db, project_sessionmaker
from hnt.db.project_migrate import PROJECT_SCHEMA_VERSION, migrate_project_db
from hnt.db.project_models import EntityType
from hnt.knowledge import service
from hnt.knowledge.service import NotFoundError


def test_schema_version_is_current() -> None:
    assert PROJECT_SCHEMA_VERSION == 6


def test_migration_adds_new_tables_and_columns(tmp_path: Path) -> None:
    engine = create_project_db(tmp_path / "b.hnt")
    with engine.begin() as conn:
        conn.execute(text("PRAGMA user_version = 2"))  # simulate an older file
    migrate_project_db(engine)
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    assert {"knowledge_entity", "glossary_entry"} <= tables
    columns = {c["name"] for c in inspector.get_columns("knowledge_entity")}
    assert "proposed_target" in columns


def test_glossary_crud(tmp_path: Path) -> None:
    maker = project_sessionmaker(create_project_db(tmp_path / "b.hnt"))
    entry = service.add_glossary(
        maker, source="Mara", target="Мара", category=EntityType.CHARACTER.value
    )
    assert entry.target == "Мара"

    updated = service.update_glossary(maker, entry.id, keep_original=True, target="Mara")
    assert updated.keep_original is True
    assert updated.target == "Mara"

    assert [g.source for g in service.list_glossary(maker)] == ["Mara"]

    service.delete_glossary(maker, entry.id)
    assert service.list_glossary(maker) == []
    with pytest.raises(NotFoundError):
        service.delete_glossary(maker, entry.id)


def test_entity_crud_and_ordering(tmp_path: Path) -> None:
    maker = project_sessionmaker(create_project_db(tmp_path / "b.hnt"))
    service.add_entity(maker, entity_type=EntityType.TERM.value, name="rare", frequency=1)
    common = service.add_entity(
        maker,
        entity_type=EntityType.CHARACTER.value,
        name="Mara",
        aliases=["the girl"],
        frequency=50,
    )
    # ordered by frequency desc
    assert [e.name for e in service.list_entities(maker)] == ["Mara", "rare"]

    approved = service.set_entity_approved(maker, common.id, True)
    assert approved.approved is True
    assert approved.aliases == ["the girl"]

    service.delete_entity(maker, common.id)
    assert [e.name for e in service.list_entities(maker)] == ["rare"]


def test_approve_entity_creates_glossary(tmp_path: Path) -> None:
    maker = project_sessionmaker(create_project_db(tmp_path / "b.hnt"))
    e1 = service.add_entity(
        maker, entity_type=EntityType.CHARACTER.value, name="Mara", proposed_target="Мара"
    )
    view = service.approve_entity(maker, e1.id)
    assert view.approved is True
    gl = {g.source: g for g in service.list_glossary(maker)}
    assert gl["Mara"].target == "Мара"
    assert gl["Mara"].keep_original is False

    # Empty proposed translation → "keep original" glossary rule.
    e2 = service.add_entity(maker, entity_type=EntityType.ORG.value, name="Acme")
    service.approve_entity(maker, e2.id)
    gl = {g.source: g for g in service.list_glossary(maker)}
    assert gl["Acme"].keep_original is True


def test_reopen_keeps_data(tmp_path: Path) -> None:
    path = tmp_path / "b.hnt"
    maker = project_sessionmaker(create_project_db(path))
    service.add_glossary(maker, source="Mara", target="Мара")
    reopened = project_sessionmaker(open_project_db(path))
    assert [g.source for g in service.list_glossary(reopened)] == ["Mara"]
