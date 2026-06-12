"""Tests for project translation settings (mode, style params, defaults)."""

from __future__ import annotations

from pathlib import Path

from hnt.db.engine import create_project_db, project_sessionmaker
from hnt.db.project_models import Project, TranslationMode
from hnt.projects.settings_service import get_settings, update_settings


def _maker(path: Path):  # type: ignore[no-untyped-def]
    maker = project_sessionmaker(create_project_db(path))
    with maker.begin() as session:
        session.add(Project(title="B", source_lang="en", target_lang="ru"))
    return maker


def test_defaults_and_update(tmp_path: Path) -> None:
    maker = _maker(tmp_path / "b.hnt")
    settings = get_settings(maker)
    assert settings.translation_mode == TranslationMode.LITERARY.value
    assert settings.style_params == {}

    updated = update_settings(
        maker,
        translation_mode=TranslationMode.AUTHOR.value,
        style_params={"humor": 80},
        default_model="claude-opus-4-8",
    )
    assert updated.translation_mode == TranslationMode.AUTHOR.value
    assert updated.style_params == {"humor": 80}
    assert updated.default_model == "claude-opus-4-8"


def test_style_params_merge(tmp_path: Path) -> None:
    maker = _maker(tmp_path / "b.hnt")
    update_settings(maker, style_params={"humor": 80})
    merged = update_settings(maker, style_params={"slang": 20})
    assert merged.style_params == {"humor": 80, "slang": 20}
