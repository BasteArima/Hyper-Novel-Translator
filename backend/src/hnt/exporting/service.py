"""Render the current translation of a project to a file.

Exporters register against a file extension; ``export_book`` dispatches on the target
path's suffix. ``Book`` is the format-agnostic intermediate (chapter title + paragraphs).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path

from docx import Document
from sqlalchemy.orm import Session, sessionmaker

from hnt.db.project_models import Chapter, Segment, Translation
from hnt.exporting.epub_export import render_epub
from hnt.exporting.markup import render_html, render_markdown, render_rtf
from hnt.exporting.pdf_export import render_pdf
from hnt.exporting.types import Book

Exporter = Callable[[Book, Path], None]
_EXPORTERS: dict[str, Exporter] = {}


class UnsupportedExportFormatError(Exception):
    """No exporter is registered for this file extension."""


def register_exporter(exts: Iterable[str], renderer: Exporter) -> None:
    """Register a renderer for one or more lowercase extensions (e.g. ``.epub``)."""
    for ext in exts:
        _EXPORTERS[ext.lower()] = renderer


def supported_export_exts() -> list[str]:
    return sorted(_EXPORTERS)


def _gather(maker: sessionmaker[Session]) -> Book:
    """Collect (chapter_title, [paragraph_text]) using current translations,
    falling back to source text for not-yet-translated segments."""
    book: Book = []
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


def _render_txt(book: Book, path: Path) -> None:
    lines: list[str] = []
    for title, texts in book:
        if title:
            lines.append(title)
            lines.append("")
        for text in texts:
            lines.append(text)
            lines.append("")
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def _render_docx(book: Book, path: Path) -> None:
    document = Document()
    for title, texts in book:
        if title:
            document.add_heading(title, level=1)
        for text in texts:
            document.add_paragraph(text)
    document.save(str(path))


register_exporter((".txt", ".text"), _render_txt)
register_exporter((".docx",), _render_docx)
register_exporter((".md", ".markdown"), render_markdown)
register_exporter((".html", ".htm", ".xhtml"), render_html)
register_exporter((".rtf",), render_rtf)
register_exporter((".epub",), render_epub)
register_exporter((".pdf",), render_pdf)


def export_book(maker: sessionmaker[Session], path: Path) -> None:
    """Export to the format implied by ``path``'s extension."""
    renderer = _EXPORTERS.get(path.suffix.lower())
    if renderer is None:
        raise UnsupportedExportFormatError(path.suffix.lower())
    renderer(_gather(maker), path)
