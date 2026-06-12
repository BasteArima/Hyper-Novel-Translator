"""Tests for document import and segmentation."""

from __future__ import annotations

from pathlib import Path

from docx import Document

from hnt.db.engine import create_project_db, project_sessionmaker
from hnt.db.project_models import Chapter, Segment, SegmentKind
from hnt.importing.docx_import import parse_docx
from hnt.importing.segmentation import segment_plain_text
from hnt.importing.service import import_book


def test_segment_plain_text_chapters_and_dialogue() -> None:
    text = (
        "Глава 1\n\nЭто первый абзац.\n\n— Привет, — сказал он.\n\nГлава 2\n\nВторой абзац здесь.\n"
    )
    book = segment_plain_text(text)
    assert [c.title for c in book.chapters] == ["Глава 1", "Глава 2"]
    assert len(book.chapters[0].segments) == 2
    assert book.chapters[0].segments[0].kind == SegmentKind.PARAGRAPH.value
    assert book.chapters[0].segments[1].kind == SegmentKind.DIALOGUE.value
    assert book.chapters[1].segments[0].text == "Второй абзац здесь."


def test_segment_plain_text_no_heading_gives_one_chapter() -> None:
    book = segment_plain_text("Просто текст.\n\nВторой абзац.")
    assert len(book.chapters) == 1
    assert book.chapters[0].title is None
    assert len(book.chapters[0].segments) == 2


def test_parse_docx(tmp_path: Path) -> None:
    doc = Document()
    doc.add_heading("Chapter 1", level=1)
    doc.add_paragraph("Hello world.")
    doc.add_paragraph("— Привет, — сказал он.")
    doc.add_heading("Chapter 2", level=1)
    doc.add_paragraph("Second chapter paragraph.")
    path = tmp_path / "book.docx"
    doc.save(str(path))

    book = parse_docx(path)
    assert [c.title for c in book.chapters] == ["Chapter 1", "Chapter 2"]
    assert len(book.chapters[0].segments) == 2
    assert book.chapters[1].segments[0].text == "Second chapter paragraph."


def test_import_book_writes_rows(tmp_path: Path) -> None:
    engine = create_project_db(tmp_path / "b.hnt")
    maker = project_sessionmaker(engine)
    with maker.begin() as session:
        from hnt.db.project_models import Project

        session.add(Project(title="T", source_lang="en", target_lang="ru"))

    book = segment_plain_text("Глава 1\n\nАбзац один.\n\nАбзац два.")
    chapters, segments = import_book(book, maker)
    assert (chapters, segments) == (1, 2)

    with maker() as session:
        chapter = session.query(Chapter).one()
        assert chapter.position == 0
        rows = session.query(Segment).order_by(Segment.position).all()
        assert [s.position for s in rows] == [0, 1]
        assert rows[0].char_count == len("Абзац один.")
        assert len(rows[0].source_hash) == 64
