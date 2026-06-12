"""Glossary import/export in CSV and JSON."""

from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy.orm import Session, sessionmaker

from hnt.db.project_models import EntityType
from hnt.knowledge.service import list_glossary, upsert_glossary

_FIELDS = ["source", "target", "keep_original", "category", "note"]


class UnsupportedGlossaryFormatError(Exception):
    """Glossary import/export only supports .csv and .json."""


@dataclass(frozen=True)
class ImportResult:
    added: int
    updated: int


def _as_bool(value: object) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "да", "y"}


def export_glossary(maker: sessionmaker[Session], path: Path) -> int:
    rows = list_glossary(maker)
    ext = path.suffix.lower()
    if ext == ".json":
        data = [
            {
                "source": r.source,
                "target": r.target,
                "keep_original": r.keep_original,
                "category": r.category,
                "note": r.note,
            }
            for r in rows
        ]
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    elif ext == ".csv":
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=_FIELDS)
        writer.writeheader()
        for r in rows:
            writer.writerow(
                {
                    "source": r.source,
                    "target": r.target,
                    "keep_original": int(r.keep_original),
                    "category": r.category,
                    "note": r.note or "",
                }
            )
        path.write_text(buffer.getvalue(), encoding="utf-8-sig")
    else:
        raise UnsupportedGlossaryFormatError(ext)
    return len(rows)


def _records_from_file(path: Path) -> list[dict[str, object]]:
    ext = path.suffix.lower()
    if ext == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, list):
            raise UnsupportedGlossaryFormatError("JSON must be a list of objects")
        return [dict(item) for item in data]
    if ext == ".csv":
        text = path.read_text(encoding="utf-8-sig")
        return [dict(row) for row in csv.DictReader(io.StringIO(text))]
    raise UnsupportedGlossaryFormatError(ext)


def import_glossary(maker: sessionmaker[Session], path: Path) -> ImportResult:
    added = updated = 0
    for record in _records_from_file(path):
        source = str(record.get("source", "")).strip()
        if not source:
            continue
        _, created = upsert_glossary(
            maker,
            source=source,
            target=str(record.get("target", "") or ""),
            keep_original=_as_bool(record.get("keep_original", False)),
            category=str(record.get("category") or EntityType.TERM.value),
            note=(str(record["note"]) if record.get("note") else None),
        )
        if created:
            added += 1
        else:
            updated += 1
    return ImportResult(added=added, updated=updated)
