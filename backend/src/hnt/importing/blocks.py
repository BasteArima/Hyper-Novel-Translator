"""Shared building blocks for markup importers (HTML / EPUB / FB2).

A *block* is one heading or one paragraph of text. Parsers turn markup into an ordered
list of blocks (or grouped per source document), and these helpers fold them into the
chapter/segment structure: a heading starts a new chapter, paragraphs become segments.
"""

from __future__ import annotations

from dataclasses import dataclass

from bs4 import BeautifulSoup, Tag

from hnt.importing.model import ParsedBook, ParsedChapter, ParsedSegment
from hnt.importing.segmentation import classify_kind

_BLOCK_TAGS = ("h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "blockquote", "subtitle")
_HEADING_TAGS = frozenset({"h1", "h2", "h3", "h4", "h5", "h6"})


@dataclass(frozen=True)
class Block:
    text: str
    is_heading: bool


def blocks_from_html(html: str) -> list[Block]:
    """Extract heading/paragraph blocks from an HTML/XHTML fragment, in order."""
    soup = BeautifulSoup(html, "html.parser")
    blocks: list[Block] = []
    for el in soup.find_all(_BLOCK_TAGS):
        if not isinstance(el, Tag):
            continue
        text = el.get_text(" ", strip=True)
        if not text:
            continue
        blocks.append(Block(text=text, is_heading=el.name in _HEADING_TAGS))
    return blocks


def book_from_blocks(blocks: list[Block]) -> ParsedBook:
    """Fold a flat block list into chapters (headings) and segments (paragraphs)."""
    book = ParsedBook()
    current = ParsedChapter(title=None)

    def flush() -> None:
        if current.segments or current.title is not None:
            book.chapters.append(current)

    for block in blocks:
        if block.is_heading:
            flush()
            current = ParsedChapter(title=block.text)
        else:
            current.segments.append(
                ParsedSegment(kind=classify_kind(block.text).value, text=block.text)
            )
    flush()
    if not book.chapters:
        book.chapters.append(ParsedChapter(title=None))
    return book


def book_from_documents(documents: list[tuple[str | None, list[Block]]]) -> ParsedBook:
    """Fold per-document block lists into a book.

    Each document becomes at least one chapter (so chapter-per-file e-books stay split
    even without inline headings). A document's own headings split it further; an
    untitled, heading-less document inherits ``title_hint`` if one is provided.
    """
    book = ParsedBook()
    for title_hint, blocks in documents:
        sub = book_from_blocks(blocks)
        if (
            len(sub.chapters) == 1
            and sub.chapters[0].title is None
            and title_hint
            and sub.chapters[0].segments
        ):
            sub.chapters[0].title = title_hint
        book.chapters.extend(c for c in sub.chapters if c.segments or c.title)
    if not book.chapters:
        book.chapters.append(ParsedChapter(title=None))
    return book
