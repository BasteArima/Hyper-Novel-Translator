"""EPUB exporter (ebooklib): one XHTML document per chapter + nav/TOC."""

from __future__ import annotations

from html import escape
from pathlib import Path

from ebooklib import epub

from hnt.exporting.types import Book


def render_epub(book: Book, path: Path) -> None:
    out = epub.EpubBook()
    out.set_identifier("hnt-translation")
    out.set_title("Перевод")
    out.set_language("und")

    chapters: list[epub.EpubHtml] = []
    links: list[epub.Link] = []
    for i, (title, texts) in enumerate(book):
        name = title or f"Глава {i + 1}"
        file_name = f"ch{i}.xhtml"
        item = epub.EpubHtml(title=name, file_name=file_name, lang="und")
        body = f"<h1>{escape(name)}</h1>" if title else ""
        body += "".join(f"<p>{escape(t)}</p>" for t in texts)
        item.content = f"<html><body>{body}</body></html>"
        out.add_item(item)
        chapters.append(item)
        links.append(epub.Link(file_name, name, f"ch{i}"))

    out.toc = tuple(links)
    out.add_item(epub.EpubNcx())
    out.add_item(epub.EpubNav())
    out.spine = ["nav", *chapters]
    epub.write_epub(str(path), out)
