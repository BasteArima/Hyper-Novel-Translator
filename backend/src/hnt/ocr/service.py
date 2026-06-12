"""OCR orchestration: pick an engine, render pages, recognize, build a ParsedBook."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

import fitz

from hnt.importing.blocks import Block, book_from_blocks
from hnt.importing.model import ParsedBook
from hnt.importing.segmentation import is_heading
from hnt.ocr.base import OcrEngine, OcrError, PageImage
from hnt.ocr.engines import CloudEngine, RapidOcrEngine, TesseractEngine

_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}
_RENDER_DPI = 200

# Order = preference when no engine is explicitly requested.
_ENGINES: list[OcrEngine] = [RapidOcrEngine(), TesseractEngine(), CloudEngine()]


@dataclass(frozen=True)
class EngineInfo:
    name: str
    available: bool


def available_engines() -> list[EngineInfo]:
    return [EngineInfo(e.name, e.is_available()) for e in _ENGINES]


def get_engine(name: str | None = None) -> OcrEngine:
    """Return the requested engine, or the first available one. Raises if none usable."""
    if name:
        for engine in _ENGINES:
            if engine.name == name:
                if not engine.is_available():
                    raise OcrError(f"Движок OCR '{name}' недоступен.")
                return engine
        raise OcrError(f"Неизвестный движок OCR: {name}")
    for engine in _ENGINES:
        if engine.is_available():
            return engine
    raise OcrError("Нет доступного движка OCR. Установите зависимости (extra 'ocr').")


def _render_pages(path: Path) -> list[PageImage]:
    ext = path.suffix.lower()
    if ext in _IMAGE_EXTS:
        return [PageImage(number=1, png=path.read_bytes())]
    pages: list[PageImage] = []
    with fitz.open(str(path)) as doc:
        for i, page in enumerate(doc, start=1):
            pix = page.get_pixmap(dpi=_RENDER_DPI)
            pages.append(PageImage(number=i, png=pix.tobytes("png")))
    return pages


def _paragraphs(text: str) -> Iterator[str]:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    chunks = re.split(r"\n\s*\n", normalized) if "\n\n" in normalized else normalized.split("\n")
    for chunk in chunks:
        para = " ".join(line.strip() for line in chunk.splitlines() if line.strip())
        if para:
            yield para


def ocr_document(
    path: Path,
    *,
    engine: OcrEngine,
    lang: str,
    on_progress: Callable[[int, int], None],
    is_cancelled: Callable[[], bool],
) -> ParsedBook:
    """OCR every page of a PDF/image into a chapter/segment book."""
    pages = _render_pages(path)
    total = len(pages)
    on_progress(0, total)

    blocks: list[Block] = []
    for index, page in enumerate(pages, start=1):
        if is_cancelled():
            break
        text = engine.recognize(page.png, lang=lang)
        for para in _paragraphs(text):
            blocks.append(Block(text=para, is_heading=is_heading(para)))
        on_progress(index, total)
    return book_from_blocks(blocks)
