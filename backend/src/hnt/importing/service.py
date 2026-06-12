"""Dispatch by file type, parse a document, and write it into a project DB.

Importers register against one or more file extensions; ``parse_file`` looks up the
right one. Adding a new format is a single ``register_importer`` call — see
``hnt.importing`` submodules for the per-format parsers.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import func
from sqlalchemy.orm import Session, sessionmaker

from hnt.db.project_models import Chapter, Project, Segment
from hnt.importing.docx_import import parse_docx
from hnt.importing.epub_import import parse_epub
from hnt.importing.fb2_import import parse_fb2
from hnt.importing.html_import import parse_html
from hnt.importing.model import ParsedBook
from hnt.importing.pdf_import import parse_pdf
from hnt.importing.rtf_import import parse_rtf
from hnt.importing.txt import parse_txt

_PLAIN_EXTS = (".txt", ".md", ".markdown", ".text")

Importer = Callable[[Path], ParsedBook]
_IMPORTERS: dict[str, Importer] = {}


class UnsupportedFormatError(Exception):
    """No importer is registered for this file extension."""


def register_importer(exts: Iterable[str], parser: Importer) -> None:
    """Register a parser for one or more lowercase extensions (e.g. ``.epub``)."""
    for ext in exts:
        _IMPORTERS[ext.lower()] = parser


def supported_import_exts() -> list[str]:
    return sorted(_IMPORTERS)


def parse_file(path: Path) -> ParsedBook:
    parser = _IMPORTERS.get(path.suffix.lower())
    if parser is None:
        raise UnsupportedFormatError(path.suffix.lower())
    return parser(path)


register_importer(_PLAIN_EXTS, parse_txt)
register_importer((".docx",), parse_docx)
register_importer((".html", ".htm", ".xhtml"), parse_html)
register_importer((".epub",), parse_epub)
register_importer((".fb2",), parse_fb2)
register_importer((".rtf",), parse_rtf)
register_importer((".pdf",), parse_pdf)


def import_book(book: ParsedBook, maker: sessionmaker[Session]) -> tuple[int, int]:
    """Append a parsed book's chapters/segments to the open project. Returns counts."""
    chapters = 0
    segments = 0
    with maker.begin() as session:
        project = session.query(Project).first()
        if project is None:
            raise ValueError("Project has no project row")
        max_pos = session.query(func.max(Chapter.position)).scalar()
        next_pos = (max_pos + 1) if max_pos is not None else 0

        for parsed_chapter in book.chapters:
            chapter = Chapter(project_id=project.id, position=next_pos, title=parsed_chapter.title)
            session.add(chapter)
            session.flush()
            next_pos += 1
            chapters += 1
            for index, parsed_segment in enumerate(parsed_chapter.segments):
                text = parsed_segment.text
                session.add(
                    Segment(
                        chapter_id=chapter.id,
                        position=index,
                        kind=parsed_segment.kind,
                        source_text=text,
                        source_hash=hashlib.sha256(text.encode("utf-8")).hexdigest(),
                        char_count=len(text),
                    )
                )
                segments += 1
    return chapters, segments


@dataclass(frozen=True)
class FileImportResult:
    path: str
    ok: bool
    chapters: int
    segments: int
    error: str | None


def import_paths(paths: Iterable[Path], maker: sessionmaker[Session]) -> list[FileImportResult]:
    """Import several files into the open project, one after another.

    Each file is independent: a parse failure (unsupported format, scanned PDF, etc.)
    is captured per file so a bad file doesn't abort the whole batch.
    """
    results: list[FileImportResult] = []
    for path in paths:
        try:
            book = parse_file(path)
            chapters, segments = import_book(book, maker)
            results.append(FileImportResult(str(path), True, chapters, segments, None))
        except Exception as exc:  # noqa: BLE001 — report per file, continue the batch
            results.append(FileImportResult(str(path), False, 0, 0, str(exc)))
    return results
