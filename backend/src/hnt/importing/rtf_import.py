"""RTF importer: strip RTF control words to plain text, then segment it."""

from __future__ import annotations

from pathlib import Path

from striprtf.striprtf import rtf_to_text

from hnt.importing.model import ParsedBook
from hnt.importing.segmentation import segment_plain_text


def parse_rtf(path: Path) -> ParsedBook:
    raw = path.read_text(encoding="utf-8", errors="replace")
    text: str = rtf_to_text(raw)  # type: ignore[no-untyped-call]
    return segment_plain_text(text)
