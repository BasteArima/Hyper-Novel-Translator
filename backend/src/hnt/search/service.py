"""Search and replace across a book's current translations (Stage 6.4).

Search can be case-sensitive, whole-word, and (for Russian) morphology-aware — matching
every inflected form of a query word. Replace is deterministic/literal (it does not
inflect the replacement) and goes through ``save_translation`` so every change is
versioned and undoable.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import cast

from sqlalchemy.orm import Session, sessionmaker

from hnt.content.service import save_translation
from hnt.db.project_models import Chapter, Segment, Translation
from hnt.search.morphology import word_forms

_EXCERPT_PAD = 40


@dataclass(frozen=True)
class MatchView:
    segment_id: int
    chapter_id: int
    chapter_title: str | None
    segment_position: int
    count: int
    excerpt: str


def _build_pattern(
    query: str, *, case_sensitive: bool, whole_word: bool, use_morphology: bool
) -> re.Pattern[str]:
    if use_morphology:
        forms = word_forms(query)
        if forms:
            alts = sorted((re.escape(f) for f in forms), key=len, reverse=True)
            core = "(?:" + "|".join(alts) + ")"
        else:
            core = re.escape(query)
    else:
        core = re.escape(query)
    if whole_word:
        core = rf"\b{core}\b"
    flags = re.UNICODE | (0 if case_sensitive else re.IGNORECASE)
    return re.compile(core, flags)


def _excerpt(content: str, match: re.Match[str]) -> str:
    start = max(0, match.start() - _EXCERPT_PAD)
    end = min(len(content), match.end() + _EXCERPT_PAD)
    piece = content[start:end].replace("\n", " ")
    return ("…" if start > 0 else "") + piece + ("…" if end < len(content) else "")


def _current_rows(session: Session) -> list[tuple[Segment, Translation]]:
    rows = (
        session.query(Segment, Translation)
        .join(Translation, Translation.segment_id == Segment.id)
        .filter(Translation.is_current.is_(True))
        .order_by(Segment.chapter_id, Segment.position)
        .all()
    )
    return cast(list[tuple[Segment, Translation]], rows)


def search(
    maker: sessionmaker[Session],
    query: str,
    *,
    case_sensitive: bool = False,
    whole_word: bool = False,
    use_morphology: bool = False,
    max_results: int = 500,
) -> list[MatchView]:
    if not query.strip():
        return []
    pattern = _build_pattern(
        query, case_sensitive=case_sensitive, whole_word=whole_word, use_morphology=use_morphology
    )
    results: list[MatchView] = []
    with maker() as session:
        titles = {c.id: c.title for c in session.query(Chapter).all()}
        for seg, tr in _current_rows(session):
            content = tr.content or ""
            matches = list(pattern.finditer(content))
            if not matches:
                continue
            results.append(
                MatchView(
                    segment_id=seg.id,
                    chapter_id=seg.chapter_id,
                    chapter_title=titles.get(seg.chapter_id),
                    segment_position=seg.position,
                    count=len(matches),
                    excerpt=_excerpt(content, matches[0]),
                )
            )
            if len(results) >= max_results:
                break
    return results


def replace_all(
    maker: sessionmaker[Session],
    query: str,
    replacement: str,
    *,
    case_sensitive: bool = False,
    whole_word: bool = False,
) -> tuple[int, int]:
    """Literal replace across current translations. Returns (segments, occurrences)."""
    if not query.strip():
        return 0, 0
    pattern = _build_pattern(
        query, case_sensitive=case_sensitive, whole_word=whole_word, use_morphology=False
    )
    edits: list[tuple[int, str]] = []
    occurrences = 0
    with maker() as session:
        for seg, tr in _current_rows(session):
            # Function replacement so backslashes in `replacement` stay literal.
            new, n = pattern.subn(lambda _m: replacement, tr.content or "")
            if n:
                edits.append((seg.id, new))
                occurrences += n
    for segment_id, new in edits:
        save_translation(maker, segment_id, new)
    return len(edits), occurrences
