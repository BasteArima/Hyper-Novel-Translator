"""Plain-text and Markdown importer."""

from __future__ import annotations

from pathlib import Path

from hnt.importing.model import ParsedBook
from hnt.importing.segmentation import segment_plain_text

_ENCODINGS = ("utf-8-sig", "utf-8", "cp1251", "latin-1")


def read_text(path: Path) -> str:
    """Read a text file, trying common encodings (UTF-8 then Cyrillic)."""
    data = path.read_bytes()
    for encoding in _ENCODINGS:
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def parse_txt(path: Path) -> ParsedBook:
    return segment_plain_text(read_text(path))
