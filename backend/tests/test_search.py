"""Tests for smart search & replace (Stage 6.4)."""

from __future__ import annotations

from pathlib import Path

from hnt.db.engine import create_project_db, project_sessionmaker
from hnt.db.project_models import Chapter, Project, Segment, Translation
from hnt.search import service
from hnt.search.morphology import is_available, word_forms


def _project(path: Path, translations: list[str]):  # type: ignore[no-untyped-def]
    maker = project_sessionmaker(create_project_db(path))
    with maker.begin() as session:
        project = Project(title="B", source_lang="en", target_lang="ru")
        chapter = Chapter(position=0, title="Глава 1")
        segs = []
        for i, tr in enumerate(translations):
            seg = Segment(position=i, source_text=f"src {i}")
            seg.translations = [Translation(content=tr, is_current=True)]
            segs.append(seg)
        chapter.segments = segs
        project.chapters = [chapter]
        session.add(project)
    return maker


def test_search_plain_and_whole_word(tmp_path: Path) -> None:
    maker = _project(tmp_path / "b.hnt", ["Кот сел на коврик.", "Котлета на столе."])
    # substring search matches both "Кот" and "Котлета"
    assert len(service.search(maker, "кот")) == 2
    # whole-word only matches the standalone "Кот"
    whole = service.search(maker, "кот", whole_word=True)
    assert len(whole) == 1
    assert whole[0].segment_position == 0


def test_search_case_sensitive(tmp_path: Path) -> None:
    maker = _project(tmp_path / "b.hnt", ["Дом и дом."])
    assert service.search(maker, "дом", case_sensitive=True)[0].count == 1
    assert service.search(maker, "дом", case_sensitive=False)[0].count == 2


def test_replace_all_versioned(tmp_path: Path) -> None:
    maker = _project(tmp_path / "b.hnt", ["Мара ушла.", "Снова Мара."])
    segments, occurrences = service.replace_all(maker, "Мара", "Мира")
    assert (segments, occurrences) == (2, 2)
    remaining = service.search(maker, "Мара", case_sensitive=True)
    assert remaining == []
    assert service.search(maker, "Мира", case_sensitive=True)[0].count == 1


def test_morphology_matches_inflections(tmp_path: Path) -> None:
    if not is_available():
        return  # pymorphy3 dictionaries not installed; skip morphology assertions
    # "кошка" in different cases should all be found by the morphology search.
    assert "кошку" in word_forms("кошка")
    maker = _project(tmp_path / "b.hnt", ["Я вижу кошку.", "История о кошке."])
    found = service.search(maker, "кошка", use_morphology=True)
    assert len(found) == 2
