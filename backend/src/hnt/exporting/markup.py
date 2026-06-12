"""Markup exporters: Markdown, HTML (with nav), RTF.

Each renders the format-agnostic ``Book`` (chapter title + paragraphs). EPUB lives in
``epub_export`` because it needs ebooklib.
"""

from __future__ import annotations

from html import escape
from pathlib import Path

from hnt.exporting.types import Book


def render_markdown(book: Book, path: Path) -> None:
    lines: list[str] = []
    for title, texts in book:
        if title:
            lines.append(f"# {title}")
            lines.append("")
        for text in texts:
            lines.append(text)
            lines.append("")
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def render_html(book: Book, path: Path) -> None:
    parts: list[str] = [
        "<!DOCTYPE html>",
        '<html lang="und"><head><meta charset="utf-8">',
        "<title>Перевод</title>",
        "<style>body{max-width:42rem;margin:2rem auto;font-family:Georgia,serif;"
        "line-height:1.6;padding:0 1rem}h1{margin-top:2.5rem}nav a{display:block}</style>",
        "</head><body>",
    ]
    nav = ["<nav><h2>Содержание</h2>"]
    for i, (title, _texts) in enumerate(book):
        if title:
            nav.append(f'<a href="#ch{i}">{escape(title)}</a>')
    nav.append("</nav>")
    parts.extend(nav)
    for i, (title, texts) in enumerate(book):
        parts.append(f'<section id="ch{i}">')
        if title:
            parts.append(f"<h1>{escape(title)}</h1>")
        for text in texts:
            parts.append(f"<p>{escape(text)}</p>")
        parts.append("</section>")
    parts.append("</body></html>")
    path.write_text("\n".join(parts) + "\n", encoding="utf-8")


def _rtf_escape(text: str) -> str:
    out: list[str] = []
    for ch in text:
        code = ord(ch)
        if ch in "\\{}":
            out.append("\\" + ch)
        elif code > 127:
            # RTF \uN needs a signed 16-bit value and an ASCII fallback char.
            signed = code if code < 32768 else code - 65536
            out.append(f"\\u{signed}?")
        else:
            out.append(ch)
    return "".join(out)


def render_rtf(book: Book, path: Path) -> None:
    parts: list[str] = [r"{\rtf1\ansi\deff0"]
    for title, texts in book:
        if title:
            parts.append(r"{\b\fs32 " + _rtf_escape(title) + r"}\par\par")
        for text in texts:
            parts.append(_rtf_escape(text) + r"\par\par")
    parts.append("}")
    path.write_text("".join(parts), encoding="utf-8")
