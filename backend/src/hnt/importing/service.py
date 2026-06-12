"""Dispatch by file type, parse a document, and write it into a project DB."""

from __future__ import annotations

import hashlib
from pathlib import Path

from sqlalchemy import func
from sqlalchemy.orm import Session, sessionmaker

from hnt.db.project_models import Chapter, Project, Segment
from hnt.importing.docx_import import parse_docx
from hnt.importing.model import ParsedBook
from hnt.importing.txt import parse_txt

_PLAIN_EXTS = {".txt", ".md", ".markdown", ".text"}


class UnsupportedFormatError(Exception):
    """No importer is registered for this file extension."""


def parse_file(path: Path) -> ParsedBook:
    ext = path.suffix.lower()
    if ext in _PLAIN_EXTS:
        return parse_txt(path)
    if ext == ".docx":
        return parse_docx(path)
    raise UnsupportedFormatError(ext)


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
