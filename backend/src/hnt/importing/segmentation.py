"""Shared segmentation helpers: paragraph splitting, kind and heading detection."""

from __future__ import annotations

import re

from hnt.db.project_models import SegmentKind
from hnt.importing.model import ParsedBook, ParsedChapter, ParsedSegment

# Lines that start a new chapter (EN + RU keywords), optionally markdown-prefixed.
_HEADING_KEYWORDS = (
    r"глава|часть|пролог|эпилог|том|"
    r"chapter|part|prologue|epilogue|book"
)
_HEADING_RE = re.compile(rf"^\s*(?:{_HEADING_KEYWORDS})\b", re.IGNORECASE)
_DIALOGUE_PREFIXES = ("—", "–", "‑", "-", "«", '"', "“", "„", "”")


def classify_kind(text: str) -> SegmentKind:
    stripped = text.lstrip()
    if stripped.startswith(_DIALOGUE_PREFIXES):
        return SegmentKind.DIALOGUE
    return SegmentKind.PARAGRAPH


def is_heading(block: str) -> bool:
    """A single short line that looks like a chapter heading."""
    lines = [ln for ln in block.splitlines() if ln.strip()]
    if len(lines) != 1:
        return False
    line = lines[0].strip()
    if line.startswith("#"):  # markdown heading
        return True
    if len(line) > 80:
        return False
    return bool(_HEADING_RE.match(line))


def heading_title(block: str) -> str:
    return block.strip().lstrip("#").strip()


def _normalize_block(block: str) -> str:
    """Join hard-wrapped lines of a paragraph into a single string."""
    return " ".join(line.strip() for line in block.splitlines() if line.strip())


def split_blocks(text: str) -> list[str]:
    """Split text into blocks separated by one or more blank lines."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    return [block for block in re.split(r"\n[ \t]*\n", normalized) if block.strip()]


def segment_plain_text(text: str) -> ParsedBook:
    """Segment plain text / Markdown into chapters and paragraph segments."""
    book = ParsedBook()
    current = ParsedChapter(title=None)

    def flush() -> None:
        if current.segments or current.title is not None:
            book.chapters.append(current)

    for block in split_blocks(text):
        if is_heading(block):
            flush()
            current = ParsedChapter(title=heading_title(block))
            continue
        normalized = _normalize_block(block)
        if normalized:
            current.segments.append(
                ParsedSegment(kind=classify_kind(normalized).value, text=normalized)
            )
    flush()

    # Guarantee at least one chapter even for empty/degenerate input.
    if not book.chapters:
        book.chapters.append(ParsedChapter(title=None))
    return book
