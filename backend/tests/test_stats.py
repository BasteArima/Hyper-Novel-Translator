"""Tests for pricing overrides, price persistence, and book statistics."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from hnt.db.engine import create_project_db, project_sessionmaker
from hnt.db.project_models import Chapter, Project, Segment, Translation
from hnt.settings import prices as price_settings
from hnt.stats.service import book_stats
from hnt.translation import pricing
from hnt.translation.pricing import Price


@pytest.fixture(autouse=True)
def _reset_pricing() -> Iterator[None]:
    pricing.set_overrides({})
    yield
    pricing.set_overrides({})


def test_overrides_take_effect() -> None:
    assert pricing.lookup_price("claude-opus-4-8") == Price(5.0, 25.0)
    pricing.set_overrides({"claude-opus-4-8": Price(1.0, 2.0)})
    assert pricing.lookup_price("claude-opus-4-8") == Price(1.0, 2.0)
    assert pricing.estimate_cost("claude-opus-4-8", 1_000_000, 1_000_000) == 3.0


def test_price_persistence_roundtrip(app_db: Path) -> None:
    price_settings.set_price("my-model", 7.0, 9.0)
    assert price_settings.load_overrides()["my-model"] == Price(7.0, 9.0)
    # set_price also applied it to the runtime table
    assert pricing.lookup_price("my-model") == Price(7.0, 9.0)

    pricing.set_overrides({})
    price_settings.reload_runtime()  # reloads from DB
    assert pricing.lookup_price("my-model") == Price(7.0, 9.0)


def test_book_stats_and_forecast(tmp_path: Path) -> None:
    maker = project_sessionmaker(create_project_db(tmp_path / "b.hnt"))
    with maker.begin() as session:
        project = Project(title="B", source_lang="en", target_lang="ru")
        chapter = Chapter(position=0)
        s0 = Segment(position=0, source_text="a")
        s1 = Segment(position=1, source_text="b")
        s0.translations = [
            Translation(
                content="A", is_current=True, prompt_tokens=100, completion_tokens=50, cost=0.5
            )
        ]
        chapter.segments = [s0, s1]
        project.chapters = [chapter]
        session.add(project)

    stats = book_stats(maker)
    assert stats.segments_total == 2
    assert stats.segments_translated == 1
    assert stats.prompt_tokens == 100
    assert stats.completion_tokens == 50
    assert stats.cost == 0.5
    # one of two translated at 0.5 → projected 1.0
    assert stats.projected_total_cost == 1.0
