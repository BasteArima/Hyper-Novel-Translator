"""Tests for the PDF importer (Stage 5.5)."""

from __future__ import annotations

from pathlib import Path

import fitz
import pytest

from hnt.importing.pdf_import import ScannedPdfError, parse_pdf


def _write_pdf(path: Path, pages: list[str]) -> None:
    doc = fitz.open()
    for body in pages:
        page = doc.new_page()
        page.insert_text((72, 72), body, fontsize=12)
    doc.save(str(path))
    doc.close()


def test_parse_pdf_extracts_text(tmp_path: Path) -> None:
    path = tmp_path / "b.pdf"
    _write_pdf(path, ["Chapter 1\n\nThe first paragraph of the story.\n\nAnother paragraph."])
    book = parse_pdf(path)
    joined = " ".join(s.text for c in book.chapters for s in c.segments)
    assert "first paragraph" in joined.lower()


def test_blank_pdf_raises_scanned(tmp_path: Path) -> None:
    path = tmp_path / "blank.pdf"
    doc = fitz.open()
    doc.new_page()  # one empty page, no text
    doc.save(str(path))
    doc.close()
    with pytest.raises(ScannedPdfError):
        parse_pdf(path)
