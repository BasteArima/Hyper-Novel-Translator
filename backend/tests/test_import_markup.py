"""Tests for HTML / FB2 / EPUB importers (Stage 5.2)."""

from __future__ import annotations

from pathlib import Path

from ebooklib import epub

from hnt.db.project_models import SegmentKind
from hnt.importing.epub_import import parse_epub
from hnt.importing.fb2_import import parse_fb2
from hnt.importing.html_import import parse_html
from hnt.importing.rtf_import import parse_rtf


def test_parse_html_splits_chapters(tmp_path: Path) -> None:
    html = (
        "<html><body>"
        "<h1>Глава 1</h1><p>Первый абзац.</p><p>— Реплика героя.</p>"
        "<h2>Глава 2</h2><p>Второй абзац.</p>"
        "</body></html>"
    )
    path = tmp_path / "b.html"
    path.write_text(html, encoding="utf-8")
    book = parse_html(path)
    assert [c.title for c in book.chapters] == ["Глава 1", "Глава 2"]
    assert book.chapters[0].segments[0].text == "Первый абзац."
    assert book.chapters[0].segments[1].kind == SegmentKind.DIALOGUE.value
    assert book.chapters[1].segments[0].text == "Второй абзац."


def test_parse_fb2_sections_become_chapters(tmp_path: Path) -> None:
    fb2 = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<FictionBook xmlns="http://www.gribuser.ru/xml/fictionbook/2.0">'
        "<body>"
        "<section><title><p>Глава 1</p></title><p>Абзац один.</p><p>Абзац два.</p></section>"
        "<section><title><p>Глава 2</p></title><p>Ещё абзац.</p></section>"
        "</body>"
        '<body name="notes"><section><p>сноска</p></section></body>'
        "</FictionBook>"
    )
    path = tmp_path / "b.fb2"
    path.write_text(fb2, encoding="utf-8")
    book = parse_fb2(path)
    assert [c.title for c in book.chapters] == ["Глава 1", "Глава 2"]
    assert book.chapters[0].segments[0].text == "Абзац один."
    # The notes body must be skipped.
    all_text = " ".join(s.text for c in book.chapters for s in c.segments)
    assert "сноска" not in all_text


def test_parse_rtf_segments(tmp_path: Path) -> None:
    rtf = r"{\rtf1\ansi Chapter 1\par\par First paragraph.\par\par Second paragraph.\par}"
    path = tmp_path / "b.rtf"
    path.write_text(rtf, encoding="utf-8")
    book = parse_rtf(path)
    assert book.chapters[0].title == "Chapter 1"
    texts = [s.text for s in book.chapters[0].segments]
    assert "First paragraph." in texts
    assert "Second paragraph." in texts


def test_parse_epub_chapter_per_document(tmp_path: Path) -> None:
    book = epub.EpubBook()
    book.set_identifier("id1")
    book.set_title("T")
    book.set_language("ru")

    c1 = epub.EpubHtml(title="Глава 1", file_name="c1.xhtml", lang="ru")
    c1.content = "<h1>Глава 1</h1><p>Текст один.</p>"
    c2 = epub.EpubHtml(title="Глава 2", file_name="c2.xhtml", lang="ru")
    c2.content = "<h1>Глава 2</h1><p>Текст два.</p>"
    book.add_item(c1)
    book.add_item(c2)
    book.toc = (
        epub.Link("c1.xhtml", "Глава 1", "c1"),
        epub.Link("c2.xhtml", "Глава 2", "c2"),
    )
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())
    book.spine = ["nav", c1, c2]

    path = tmp_path / "b.epub"
    epub.write_epub(str(path), book)

    parsed = parse_epub(path)
    titles = [c.title for c in parsed.chapters]
    assert "Глава 1" in titles and "Глава 2" in titles
    joined = " ".join(s.text for c in parsed.chapters for s in c.segments)
    assert "Текст один." in joined and "Текст два." in joined
    # The nav/TOC document must not leak in as a chapter of link items.
    assert all("c1.xhtml" not in s.text for c in parsed.chapters for s in c.segments)
