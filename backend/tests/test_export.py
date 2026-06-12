"""Tests for exporting a translated project to TXT and DOCX."""

from __future__ import annotations

from pathlib import Path

import pytest
from docx import Document

from hnt.db.engine import create_project_db, project_sessionmaker
from hnt.db.project_models import Chapter, Project, Segment, Translation
from hnt.exporting.service import UnsupportedExportFormatError, export_book


def _project(path: Path) -> object:
    maker = project_sessionmaker(create_project_db(path))
    with maker.begin() as session:
        project = Project(title="B", source_lang="en", target_lang="ru")
        chapter = Chapter(position=0, title="Глава 1")
        seg0 = Segment(position=0, source_text="Hello.")
        seg1 = Segment(position=1, source_text="Untranslated.")
        seg0.translations = [Translation(content="Привет.", is_current=True)]
        chapter.segments = [seg0, seg1]
        project.chapters = [chapter]
        session.add(project)
    return maker


def test_export_txt_uses_translation_then_source(tmp_path: Path) -> None:
    maker = _project(tmp_path / "b.hnt")
    out = tmp_path / "out.txt"
    export_book(maker, out)  # type: ignore[arg-type]
    text = out.read_text(encoding="utf-8")
    assert "Глава 1" in text
    assert "Привет." in text  # translated segment
    assert "Untranslated." in text  # falls back to source


def test_export_docx_has_heading_and_paragraphs(tmp_path: Path) -> None:
    maker = _project(tmp_path / "b.hnt")
    out = tmp_path / "out.docx"
    export_book(maker, out)  # type: ignore[arg-type]
    doc = Document(str(out))
    texts = [p.text for p in doc.paragraphs]
    assert "Глава 1" in texts
    assert "Привет." in texts


def test_export_markdown_has_heading(tmp_path: Path) -> None:
    maker = _project(tmp_path / "b.hnt")
    out = tmp_path / "out.md"
    export_book(maker, out)  # type: ignore[arg-type]
    text = out.read_text(encoding="utf-8")
    assert "# Глава 1" in text
    assert "Привет." in text


def test_export_html_has_nav_and_sections(tmp_path: Path) -> None:
    maker = _project(tmp_path / "b.hnt")
    out = tmp_path / "out.html"
    export_book(maker, out)  # type: ignore[arg-type]
    text = out.read_text(encoding="utf-8")
    assert "<nav>" in text
    assert "<h1>Глава 1</h1>" in text
    assert "<p>Привет.</p>" in text


def test_export_rtf_escapes_unicode(tmp_path: Path) -> None:
    maker = _project(tmp_path / "b.hnt")
    out = tmp_path / "out.rtf"
    export_book(maker, out)  # type: ignore[arg-type]
    text = out.read_text(encoding="utf-8")
    assert text.startswith(r"{\rtf1")
    assert r"\u" in text  # Cyrillic escaped as \uN


def test_export_epub_roundtrips(tmp_path: Path) -> None:
    from hnt.importing.epub_import import parse_epub

    maker = _project(tmp_path / "b.hnt")
    out = tmp_path / "out.epub"
    export_book(maker, out)  # type: ignore[arg-type]
    assert out.exists()
    reparsed = parse_epub(out)
    joined = " ".join(s.text for c in reparsed.chapters for s in c.segments)
    assert "Привет." in joined


def test_export_unsupported_format(tmp_path: Path) -> None:
    maker = _project(tmp_path / "b.hnt")
    with pytest.raises(UnsupportedExportFormatError):
        export_book(maker, tmp_path / "out.zzz")  # type: ignore[arg-type]
