"""Reflowed PDF export (Stage 5.8, Variant A).

Renders the translation as a clean, freshly typeset PDF: text flows with automatic
page breaks (like a DOCX), using PyMuPDF's HTML Story engine and a bundled Unicode
font (DejaVu Sans) so non-Latin scripts (Cyrillic etc.) render correctly. This is the
"page break" output — it does NOT preserve the original PDF's pixel layout (for that,
see the overlay exporter).
"""

from __future__ import annotations

import sys
from html import escape
from pathlib import Path

import fitz

from hnt.exporting.types import Book


def _font_dir() -> Path:
    """Locate the bundled fonts dir, in source and in a PyInstaller bundle."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", ".")) / "hnt" / "assets" / "fonts"
    return Path(__file__).resolve().parent.parent / "assets" / "fonts"


FONT_DIR = _font_dir()
FONT_FILE = "DejaVuSans.ttf"

_CSS = """
@font-face { font-family: book; src: url(DejaVuSans.ttf); }
body { font-family: book; font-size: 11pt; line-height: 1.5; }
h1 { font-family: book; font-size: 17pt; margin: 1.2em 0 0.6em 0; }
p { margin: 0 0 0.6em 0; text-align: justify; }
"""


def _html(book: Book) -> str:
    parts: list[str] = []
    for title, texts in book:
        if title:
            parts.append(f"<h1>{escape(title)}</h1>")
        for text in texts:
            parts.append(f"<p>{escape(text)}</p>")
    return "<html><body>" + ("".join(parts) or "<p></p>") + "</body></html>"


def render_pdf(book: Book, path: Path) -> None:
    archive = fitz.Archive(str(FONT_DIR))
    story = fitz.Story(html=_html(book), user_css=_CSS, archive=archive)
    writer = fitz.DocumentWriter(str(path))
    mediabox = fitz.paper_rect("a4")
    where = mediabox + (50, 60, -50, -50)

    more = 1
    while more:
        device = writer.begin_page(mediabox)
        more, _filled = story.place(where)
        story.draw(device)
        writer.end_page()
    writer.close()
