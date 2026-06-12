"""HTML importer: headings split chapters, paragraphs become segments."""

from __future__ import annotations

from pathlib import Path

from hnt.importing.blocks import blocks_from_html, book_from_blocks
from hnt.importing.model import ParsedBook


def parse_html(path: Path) -> ParsedBook:
    html = path.read_text(encoding="utf-8", errors="replace")
    return book_from_blocks(blocks_from_html(html))
