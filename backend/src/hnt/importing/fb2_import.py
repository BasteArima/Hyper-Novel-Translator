"""FB2 importer (XML): sections become chapters, <p> become segments."""

from __future__ import annotations

from pathlib import Path

from bs4 import BeautifulSoup, Tag

from hnt.importing.blocks import Block, book_from_blocks
from hnt.importing.model import ParsedBook


def _title_text(title: Tag) -> str:
    paras = title.find_all("p")
    if paras:
        return " ".join(p.get_text(" ", strip=True) for p in paras if p.get_text(strip=True))
    return title.get_text(" ", strip=True)


def _walk_section(section: Tag, blocks: list[Block]) -> None:
    for child in section.find_all(recursive=False):
        if not isinstance(child, Tag):
            continue
        name = child.name
        if name == "title":
            text = _title_text(child)
            if text:
                blocks.append(Block(text=text, is_heading=True))
        elif name == "section":
            _walk_section(child, blocks)
        elif name in ("p", "subtitle"):
            text = child.get_text(" ", strip=True)
            if text:
                blocks.append(Block(text=text, is_heading=False))


def parse_fb2(path: Path) -> ParsedBook:
    content = path.read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(content, "xml")
    blocks: list[Block] = []
    for body in soup.find_all("body"):
        if not isinstance(body, Tag):
            continue
        if str(body.get("name") or "").lower() == "notes":
            continue
        # Walk the body's own direct sections (and any stray top-level paragraphs).
        for child in body.find_all(recursive=False):
            if not isinstance(child, Tag):
                continue
            if child.name == "section":
                _walk_section(child, blocks)
            elif child.name in ("p", "subtitle", "title"):
                text = child.get_text(" ", strip=True)
                if text:
                    blocks.append(Block(text=text, is_heading=child.name == "title"))
    return book_from_blocks(blocks)
