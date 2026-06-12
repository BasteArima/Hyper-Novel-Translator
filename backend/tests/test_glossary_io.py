"""Tests for glossary CSV/JSON import-export and upsert."""

from __future__ import annotations

from pathlib import Path

import pytest

from hnt.db.engine import create_project_db, project_sessionmaker
from hnt.db.project_models import EntityType
from hnt.knowledge import service
from hnt.knowledge.io import (
    UnsupportedGlossaryFormatError,
    export_glossary,
    import_glossary,
)


def _maker(path: Path):  # type: ignore[no-untyped-def]
    return project_sessionmaker(create_project_db(path))


def _seed(maker) -> None:  # type: ignore[no-untyped-def]
    service.add_glossary(maker, source="Mara", target="Мара", category=EntityType.CHARACTER.value)
    service.add_glossary(maker, source="Acme", target="", keep_original=True)


@pytest.mark.parametrize("ext", [".csv", ".json"])
def test_export_then_import_roundtrip(tmp_path: Path, ext: str) -> None:
    src = _maker(tmp_path / "src.hnt")
    _seed(src)
    out = tmp_path / f"glossary{ext}"
    assert export_glossary(src, out) == 2

    dst = _maker(tmp_path / "dst.hnt")
    result = import_glossary(dst, out)
    assert (result.added, result.updated) == (2, 0)

    rows = {g.source: g for g in service.list_glossary(dst)}
    assert rows["Mara"].target == "Мара"
    assert rows["Acme"].keep_original is True

    # Re-importing updates, not adds.
    again = import_glossary(dst, out)
    assert (again.added, again.updated) == (0, 2)


def test_upsert_updates_existing(tmp_path: Path) -> None:
    maker = _maker(tmp_path / "b.hnt")
    _, created1 = service.upsert_glossary(maker, source="Mara", target="Мара")
    _, created2 = service.upsert_glossary(maker, source="Mara", target="Мэра")
    assert created1 is True
    assert created2 is False
    assert service.list_glossary(maker)[0].target == "Мэра"


def test_export_unsupported_format(tmp_path: Path) -> None:
    maker = _maker(tmp_path / "b.hnt")
    with pytest.raises(UnsupportedGlossaryFormatError):
        export_glossary(maker, tmp_path / "g.txt")
