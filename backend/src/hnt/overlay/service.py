"""Overlay the translation onto the original PDF, preserving its layout and images.

The original PDF's text blocks are re-extracted in the same deterministic order the PDF
importer used, so paragraph blocks pair 1:1 with the project's translated segments
(heading blocks were turned into chapter titles at import and carry no segment, so they
are skipped and left in the original language). Each paragraph block's original text is
covered with a white box and the translation is drawn in its place.

Because a translation is usually longer than the source, it may not fit the original
box. The original text is removed via redaction (so it can't be selected/extracted),
then the translation is drawn in its place. Two modes:
- ``shrink``: reduce the font until it fits (down to a floor); blocks that still
  overflow at the floor are reported.
- ``spill``: keep a readable font and let overflow spill past the box; spilled blocks
  are reported.

Page breaks are impossible here by definition (that would desync the original page);
for a reflowed, paginated PDF use the normal ``.pdf`` export instead.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import fitz
from sqlalchemy.orm import Session, sessionmaker

from hnt.db.project_models import Chapter, Segment, Translation
from hnt.exporting.pdf_export import FONT_DIR, FONT_FILE
from hnt.importing.segmentation import is_heading

_FONT_NAME = "ovl"
_FONT_PATH = str(FONT_DIR / FONT_FILE)
_MAX_FONTSIZE = 11.0
_MIN_FONTSIZE = 5.0


class OverlayError(Exception):
    """The overlay export could not be produced."""


@dataclass(frozen=True)
class OverlayReport:
    path: str
    pages: int
    blocks_translated: int
    overflow_blocks: int
    untranslated_left: int


def _translations(maker: sessionmaker[Session]) -> list[str]:
    """Flatten current translations (falling back to source) in reading order."""
    with maker() as session:
        chapters = session.query(Chapter).order_by(Chapter.position).all()
        out: list[str] = []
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
            for seg in segments:
                out.append(current.get(seg.id) or seg.source_text)
    return out


def _fit_fontsize(
    scratch: fitz.Document, page_rect: fitz.Rect, rect: fitz.Rect, text: str
) -> float | None:
    """Largest font (<= max, >= min) that fits ``text`` in ``rect``; None if none fits.

    Measured on a throwaway page so the real page is never mutated by probing.
    """
    size = _MAX_FONTSIZE
    while size >= _MIN_FONTSIZE:
        probe = scratch.new_page(width=page_rect.width, height=page_rect.height)
        leftover = probe.insert_textbox(
            rect, text, fontname=_FONT_NAME, fontfile=_FONT_PATH, fontsize=size
        )
        scratch.delete_page(scratch.page_count - 1)
        if leftover >= 0:
            return size
        size -= 0.5
    return None


def export_overlay(
    maker: sessionmaker[Session], *, source_pdf: Path, out: Path, mode: str = "shrink"
) -> OverlayReport:
    if not source_pdf.exists():
        raise OverlayError(f"Исходный PDF не найден: {source_pdf}")
    if mode not in ("shrink", "spill"):
        raise OverlayError(f"Неизвестный режим: {mode}")

    queue = _translations(maker)
    index = 0
    translated = 0
    overflow = 0

    doc = fitz.open(str(source_pdf))
    scratch = fitz.open()
    try:
        for page in doc:
            page_rect = page.rect
            placements: list[tuple[fitz.Rect, str]] = []
            for block in page.get_text("blocks"):
                if len(block) >= 7 and block[6] != 0:
                    continue  # image block
                raw = str(block[4]).strip()
                if not raw or is_heading(raw):
                    continue  # heading → no segment; leave original
                if index >= len(queue):
                    continue
                placements.append((fitz.Rect(block[0], block[1], block[2], block[3]), queue[index]))
                index += 1

            # Remove the original text under each block, then draw translations on top.
            for rect, _text in placements:
                page.add_redact_annot(rect, fill=(1, 1, 1))
            if placements:
                page.apply_redactions()
            for rect, text in placements:
                size = _fit_fontsize(scratch, page_rect, rect, text)
                if size is None:
                    overflow += 1
                    size = _MIN_FONTSIZE if mode == "shrink" else _MAX_FONTSIZE
                page.insert_textbox(
                    rect, text, fontname=_FONT_NAME, fontfile=_FONT_PATH, fontsize=size
                )
                translated += 1
        pages = doc.page_count
        doc.save(str(out))
    finally:
        scratch.close()
        doc.close()

    return OverlayReport(
        path=str(out),
        pages=pages,
        blocks_translated=translated,
        overflow_blocks=overflow,
        untranslated_left=max(0, len(queue) - index),
    )
