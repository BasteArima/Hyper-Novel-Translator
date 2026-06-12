"""Render the current translation of a project to a file."""

from __future__ import annotations

from pathlib import Path

from docx import Document
from sqlalchemy.orm import Session, sessionmaker

from hnt.db.project_models import Chapter, Segment, Translation

_TXT_EXTS = {".txt", ".md", ".text"}


class UnsupportedExportFormatError(Exception):
    """No exporter is registered for this file extension."""


def _gather(maker: sessionmaker[Session]) -> list[tuple[str | None, list[str]]]:
    """Collect (chapter_title, [paragraph_text]) using current translations,
    falling back to source text for not-yet-translated segments."""
    book: list[tuple[str | None, list[str]]] = []
    with maker() as session:
        chapters = session.query(Chapter).order_by(Chapter.position).all()
        for chapter in chapters:
            segments = (
                session.query(Segment)
                .filter(Segment.chapter_id == chapter.id)
                .order_by(Segment.position)
                .all()
            )
            current = {
                t.segment_id: t.content
                for t in session.query(Translation).filter(
                    Translation.segment_id.in_([s.id for s in segments]),
                    Translation.is_current.is_(True),
                )
            }
            texts = [current.get(s.id) or s.source_text for s in segments]
            book.append((chapter.title, texts))
    return book


def _render_txt(book: list[tuple[str | None, list[str]]], path: Path) -> None:
    lines: list[str] = []
    for title, texts in book:
        if title:
            lines.append(title)
            lines.append("")
        for text in texts:
            lines.append(text)
            lines.append("")
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def _render_docx(book: list[tuple[str | None, list[str]]], path: Path) -> None:
    document = Document()
    for title, texts in book:
        if title:
            document.add_heading(title, level=1)
        for text in texts:
            document.add_paragraph(text)
    document.save(str(path))


def export_book(maker: sessionmaker[Session], path: Path) -> None:
    """Export to the format implied by ``path``'s extension."""
    ext = path.suffix.lower()
    book = _gather(maker)
    if ext in _TXT_EXTS:
        _render_txt(book, path)
    elif ext == ".docx":
        _render_docx(book, path)
    else:
        raise UnsupportedExportFormatError(ext)
