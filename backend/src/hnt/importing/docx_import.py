"""DOCX importer (python-docx). Heading-styled paragraphs split chapters."""

from __future__ import annotations

from pathlib import Path

from docx import Document

from hnt.importing.model import ParsedBook, ParsedChapter, ParsedSegment
from hnt.importing.segmentation import classify_kind

_HEADING_STYLE_PREFIXES = ("heading", "title", "заголовок", "название")


def _is_heading_style(style_name: str) -> bool:
    name = style_name.lower()
    return any(name.startswith(prefix) for prefix in _HEADING_STYLE_PREFIXES)


def parse_docx(path: Path) -> ParsedBook:
    document = Document(str(path))
    book = ParsedBook()
    current = ParsedChapter(title=None)

    def flush() -> None:
        if current.segments or current.title is not None:
            book.chapters.append(current)

    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if not text:
            continue
        style_name = paragraph.style.name if paragraph.style else ""
        if _is_heading_style(style_name or ""):
            flush()
            current = ParsedChapter(title=text)
            continue
        current.segments.append(ParsedSegment(kind=classify_kind(text).value, text=text))

    flush()
    if not book.chapters:
        book.chapters.append(ParsedChapter(title=None))
    return book
