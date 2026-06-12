"""Tests for the import/export format registries (Stage 5.1)."""

from __future__ import annotations

from pathlib import Path

import pytest

from hnt.exporting.service import (
    UnsupportedExportFormatError,
    register_exporter,
    supported_export_exts,
)
from hnt.importing.model import ParsedBook, ParsedChapter
from hnt.importing.service import (
    UnsupportedFormatError,
    parse_file,
    register_importer,
    supported_import_exts,
)


def test_builtin_import_exts_registered() -> None:
    exts = set(supported_import_exts())
    assert {".txt", ".md", ".docx"} <= exts


def test_builtin_export_exts_registered() -> None:
    exts = set(supported_export_exts())
    assert {".txt", ".docx"} <= exts


def test_parse_file_unsupported_raises(tmp_path: Path) -> None:
    bogus = tmp_path / "book.xyz"
    bogus.write_text("hi", encoding="utf-8")
    with pytest.raises(UnsupportedFormatError):
        parse_file(bogus)


def test_register_importer_dispatches(tmp_path: Path) -> None:
    def fake_parser(path: Path) -> ParsedBook:
        book = ParsedBook()
        book.chapters.append(ParsedChapter(title="X"))
        return book

    register_importer((".fake",), fake_parser)
    try:
        assert ".fake" in supported_import_exts()
        target = tmp_path / "b.fake"
        target.write_text("ignored", encoding="utf-8")
        result = parse_file(target)
        assert result.chapters[0].title == "X"
    finally:
        from hnt.importing.service import _IMPORTERS

        _IMPORTERS.pop(".fake", None)


def test_export_unsupported_raises(tmp_path: Path) -> None:
    # Re-registering is idempotent; assert the error path on a never-registered ext.
    register_exporter((), lambda book, path: None)
    with pytest.raises(UnsupportedExportFormatError):
        from hnt.exporting.service import export_book

        # No project needed: dispatch happens before the DB is touched.
        export_book(None, tmp_path / "out.zzz")  # type: ignore[arg-type]
