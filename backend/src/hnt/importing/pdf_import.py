"""PDF importer (PyMuPDF): extract the text layer into chapters/paragraphs.

Each PDF text block becomes a paragraph; block lines are joined. Heading-looking
blocks start a new chapter. A PDF with (almost) no extractable text is a scan — we
raise :class:`ScannedPdfError` so the caller can route the user to OCR (Stage 5.6).
"""

from __future__ import annotations

from pathlib import Path

import fitz

from hnt.importing.blocks import Block, book_from_blocks
from hnt.importing.model import ParsedBook
from hnt.importing.segmentation import is_heading

# Below this many extracted characters we treat the document as an image-only scan.
_MIN_TEXT_CHARS = 40


class ScannedPdfError(Exception):
    """The PDF has no usable text layer (likely a scan) — OCR is required."""


def _page_blocks(page: fitz.Page) -> list[str]:
    raw = page.get_text("blocks")
    texts: list[str] = []
    for block in raw:
        # block = (x0, y0, x1, y1, text, block_no, block_type); type 0 == text.
        if len(block) >= 7 and block[6] != 0:
            continue
        text = str(block[4]).strip()
        if text:
            texts.append(text)
    return texts


def extract_pdf_blocks(path: Path) -> list[str]:
    """Return raw text blocks across all pages (paragraph-ish), in reading order."""
    blocks: list[str] = []
    with fitz.open(str(path)) as doc:
        for page in doc:
            blocks.extend(_page_blocks(page))
    return blocks


def parse_pdf(path: Path) -> ParsedBook:
    raw_blocks = extract_pdf_blocks(path)
    if sum(len(b) for b in raw_blocks) < _MIN_TEXT_CHARS:
        raise ScannedPdfError(str(path))

    blocks: list[Block] = []
    for raw in raw_blocks:
        normalized = " ".join(line.strip() for line in raw.splitlines() if line.strip())
        if not normalized:
            continue
        blocks.append(Block(text=normalized, is_heading=is_heading(raw)))
    return book_from_blocks(blocks)
