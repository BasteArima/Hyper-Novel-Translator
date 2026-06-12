"""EPUB importer (ebooklib): each spine document is at least one chapter."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import ebooklib
from ebooklib import epub

from hnt.importing.blocks import Block, blocks_from_html, book_from_documents
from hnt.importing.model import ParsedBook


def _toc_titles(book: epub.EpubBook) -> dict[str, str]:
    """Map document file name → title from the table of contents."""
    titles: dict[str, str] = {}

    def walk(items: Any) -> None:
        for entry in items:
            if isinstance(entry, tuple):
                section, children = entry[0], entry[1]
                if getattr(section, "href", None) and getattr(section, "title", None):
                    titles.setdefault(section.href.split("#")[0], section.title)
                walk(children)
            elif getattr(entry, "href", None) and getattr(entry, "title", None):
                titles.setdefault(entry.href.split("#")[0], entry.title)

    walk(book.toc)
    return titles


def parse_epub(path: Path) -> ParsedBook:
    book = epub.read_epub(str(path), options={"ignore_ncx": False})
    titles = _toc_titles(book)

    documents: list[tuple[str | None, list[Block]]] = []
    for item_id, _linear in book.spine:
        item = book.get_item_with_id(item_id)
        if item is None or item.get_type() != ebooklib.ITEM_DOCUMENT:
            continue
        if isinstance(item, epub.EpubNav):  # skip the navigation/TOC document
            continue
        html = item.get_content().decode("utf-8", errors="replace")
        blocks = blocks_from_html(html)
        if not blocks:
            continue
        title_hint = titles.get(item.get_name())
        documents.append((title_hint, blocks))

    return book_from_documents(documents)
