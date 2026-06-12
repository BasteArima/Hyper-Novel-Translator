"""Tests for the offline consistency checker (Stage 4.1)."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy.orm import Session, sessionmaker

from hnt.db.engine import create_project_db, project_sessionmaker
from hnt.db.project_models import (
    Chapter,
    GlossaryEntry,
    Project,
    Segment,
    SegmentStatus,
    Translation,
)
from hnt.qa.consistency import check_consistency


def _maker(tmp_path: Path) -> sessionmaker[Session]:
    return project_sessionmaker(create_project_db(tmp_path / "b.hnt"))


def _seed_segment(
    session: Session,
    chapter: Chapter,
    position: int,
    source: str,
    *,
    translation: str | None,
    status: str = SegmentStatus.TRANSLATED.value,
) -> Segment:
    seg = Segment(chapter_id=chapter.id, position=position, source_text=source, status=status)
    session.add(seg)
    session.flush()
    if translation is not None:
        session.add(Translation(segment_id=seg.id, content=translation, is_current=True))
        session.flush()
    return seg


def _base(session: Session) -> Chapter:
    project = Project(title="T", source_lang="en", target_lang="ru")
    session.add(project)
    session.flush()
    chapter = Chapter(project_id=project.id, position=0, title="One")
    session.add(chapter)
    session.flush()
    return chapter


def test_untranslated_flagged(tmp_path: Path) -> None:
    maker = _maker(tmp_path)
    with maker.begin() as session:
        chapter = _base(session)
        _seed_segment(session, chapter, 0, "Hello there", translation="  ")
    report = check_consistency(maker)
    kinds = [i.kind for i in report.issues]
    assert "untranslated" in kinds
    assert report.counts["error"] == 1


def test_glossary_keep_and_missing(tmp_path: Path) -> None:
    maker = _maker(tmp_path)
    with maker.begin() as session:
        chapter = _base(session)
        session.add(GlossaryEntry(source="Mara", target="", keep_original=True))
        session.add(GlossaryEntry(source="dragon", target="дракон", keep_original=False))
        session.flush()
        # keep-original violated: Mara translated away; glossary target missing for dragon.
        _seed_segment(session, chapter, 0, "Mara saw a dragon", translation="Мара увидела ящера")
    report = check_consistency(maker)
    # "Mara" (keep-original) was transliterated to "Мара" — verbatim term absent -> flagged.
    assert any(i.kind == "glossary_keep" and i.term == "Mara" for i in report.issues)
    assert any(i.kind == "glossary_missing" and i.term == "dragon" for i in report.issues)


def test_clean_translation_has_no_glossary_issues(tmp_path: Path) -> None:
    maker = _maker(tmp_path)
    with maker.begin() as session:
        chapter = _base(session)
        session.add(GlossaryEntry(source="dragon", target="дракон", keep_original=False))
        session.flush()
        _seed_segment(session, chapter, 0, "a dragon", translation="дракон")
    report = check_consistency(maker)
    assert all(i.kind != "glossary_missing" for i in report.issues)


def test_number_mismatch(tmp_path: Path) -> None:
    maker = _maker(tmp_path)
    with maker.begin() as session:
        chapter = _base(session)
        _seed_segment(session, chapter, 0, "There were 42 soldiers", translation="Были солдаты")
    report = check_consistency(maker)
    assert any(i.kind == "number_mismatch" for i in report.issues)


def test_repeated_source_diverges(tmp_path: Path) -> None:
    maker = _maker(tmp_path)
    with maker.begin() as session:
        chapter = _base(session)
        _seed_segment(
            session, chapter, 0, "The door was locked.", translation="Дверь была заперта."
        )
        _seed_segment(
            session, chapter, 1, "The door was locked.", translation="Дверь оказалась закрыта."
        )
    report = check_consistency(maker)
    assert any(i.kind == "repeated_diverges" for i in report.issues)


def test_identical_repeats_no_issue(tmp_path: Path) -> None:
    maker = _maker(tmp_path)
    with maker.begin() as session:
        chapter = _base(session)
        _seed_segment(
            session, chapter, 0, "The door was locked.", translation="Дверь была заперта."
        )
        _seed_segment(
            session, chapter, 1, "The door was locked.", translation="Дверь была заперта."
        )
    report = check_consistency(maker)
    assert all(i.kind != "repeated_diverges" for i in report.issues)
    assert report.segments_checked == 2
