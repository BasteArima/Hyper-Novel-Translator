"""Tests for reflowed PDF export (5.8 Variant A) and PDF overlay (Variant B)."""

from __future__ import annotations

from pathlib import Path

import fitz

from hnt.db.engine import create_project_db, project_sessionmaker
from hnt.db.project_models import Chapter, Project, Segment, Translation
from hnt.exporting.service import export_book
from hnt.overlay.service import export_overlay


def _project(path: Path):  # type: ignore[no-untyped-def]
    maker = project_sessionmaker(create_project_db(path))
    with maker.begin() as session:
        project = Project(title="B", source_lang="en", target_lang="ru")
        chapter = Chapter(position=0, title="Глава 1")
        seg0 = Segment(position=0, source_text="A dragon flew over the city.")
        seg1 = Segment(position=1, source_text="The knight watched in silence.")
        seg0.translations = [Translation(content="Дракон пролетел над городом.", is_current=True)]
        seg1.translations = [Translation(content="Рыцарь молча наблюдал.", is_current=True)]
        chapter.segments = [seg0, seg1]
        project.chapters = [chapter]
        session.add(project)
    return maker


def test_reflow_pdf_export_has_translated_text(tmp_path: Path) -> None:
    maker = _project(tmp_path / "b.hnt")
    out = tmp_path / "out.pdf"
    export_book(maker, out)  # type: ignore[arg-type]
    assert out.exists()
    with fitz.open(str(out)) as doc:
        text = "".join(page.get_text() for page in doc)
    assert "Дракон пролетел над городом." in text
    assert "Глава 1" in text


def _source_pdf(path: Path) -> None:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 100), "A dragon flew over the city.", fontsize=12)
    page.insert_text((72, 140), "The knight watched in silence.", fontsize=12)
    doc.save(str(path))
    doc.close()


def test_overlay_replaces_source_with_translation(tmp_path: Path) -> None:
    maker = _project(tmp_path / "b.hnt")
    src = tmp_path / "src.pdf"
    _source_pdf(src)
    out = tmp_path / "overlay.pdf"
    report = export_overlay(maker, source_pdf=src, out=out, mode="shrink")
    assert out.exists()
    assert report.blocks_translated == 2
    with fitz.open(str(out)) as doc:
        text = "".join(page.get_text() for page in doc)
    assert "Дракон пролетел над городом." in text
    # The original English line was covered/replaced.
    assert "A dragon flew over the city." not in text
