"""Tests for the OCR service with a fake engine (no real OCR binary)."""

from __future__ import annotations

from pathlib import Path

import fitz
import pytest

from hnt.ocr.base import OcrError
from hnt.ocr.service import available_engines, get_engine, ocr_document


class _FakeEngine:
    name = "fake"

    def __init__(self) -> None:
        self.calls = 0

    def is_available(self) -> bool:
        return True

    def recognize(self, png: bytes, *, lang: str) -> str:
        self.calls += 1
        return f"Глава {self.calls}\n\nСтраничный текст номер {self.calls}."


def _blank_pdf(path: Path, pages: int) -> None:
    doc = fitz.open()
    for _ in range(pages):
        doc.new_page()
    doc.save(str(path))
    doc.close()


def test_available_engines_lists_known() -> None:
    names = {e.name for e in available_engines()}
    assert {"rapidocr", "tesseract", "cloud"} <= names


def test_get_engine_unknown_raises() -> None:
    with pytest.raises(OcrError):
        get_engine("does-not-exist")


def test_ocr_document_builds_book(tmp_path: Path) -> None:
    pdf = tmp_path / "scan.pdf"
    _blank_pdf(pdf, pages=2)
    engine = _FakeEngine()
    progress: list[tuple[int, int]] = []
    book = ocr_document(
        pdf,
        engine=engine,
        lang="ru",
        on_progress=lambda d, t: progress.append((d, t)),
        is_cancelled=lambda: False,
    )
    assert engine.calls == 2
    assert progress[-1] == (2, 2)
    titles = [c.title for c in book.chapters]
    assert "Глава 1" in titles and "Глава 2" in titles
    joined = " ".join(s.text for c in book.chapters for s in c.segments)
    assert "Страничный текст номер 1." in joined


def test_ocr_document_image_single_page(tmp_path: Path) -> None:
    # A 1x1 PNG is enough; the fake engine ignores pixels.
    img = tmp_path / "page.png"
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 4, 4))
    pix.save(str(img))
    engine = _FakeEngine()
    book = ocr_document(
        img, engine=engine, lang="en", on_progress=lambda d, t: None, is_cancelled=lambda: False
    )
    assert engine.calls == 1
    assert book.chapters
