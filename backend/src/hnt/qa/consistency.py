"""Offline consistency checker (Stage 4.1).

Scans the whole book *without* an LLM and reports deterministic quality issues:

- ``untranslated``        — a segment marked translated/edited but with empty output.
- ``glossary_missing``    — a glossary term (with a target) appears in the source but its
                            approved translation is absent from the output.
- ``glossary_keep``       — a "keep original" term appears in the source but the verbatim
                            term is missing from the output (it was translated away).
- ``repeated_diverges``   — identical source text rendered with different translations.
- ``number_mismatch``     — the multiset of digit groups differs between source and output.

The checker is cheap and side-effect free; it is run on demand from the QA panel and
returns a structured report that the UI links back to the offending segment.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

from sqlalchemy.orm import Session, sessionmaker

from hnt.db.project_models import (
    Chapter,
    GlossaryEntry,
    Segment,
    SegmentStatus,
    Translation,
)

# Severity ranking used for ordering/filtering in the UI.
SEVERITY_ORDER = {"error": 0, "warning": 1, "info": 2}

# Statuses that mean "this segment is supposed to have a translation".
_TRANSLATED_STATUSES = frozenset(
    {SegmentStatus.TRANSLATED.value, SegmentStatus.EDITED.value, SegmentStatus.APPROVED.value}
)

_WORDLIKE_RE = re.compile(r"\w", re.UNICODE)
_NUMBER_RE = re.compile(r"\d+")
_EXCERPT_LEN = 160


@dataclass(frozen=True)
class ConsistencyIssue:
    kind: str
    severity: str
    chapter_id: int
    chapter_title: str | None
    segment_id: int
    segment_position: int
    message: str
    term: str | None
    source_excerpt: str
    target_excerpt: str


@dataclass(frozen=True)
class ConsistencyReport:
    issues: list[ConsistencyIssue]
    segments_checked: int
    counts: dict[str, int]  # severity -> count


def _excerpt(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= _EXCERPT_LEN else text[: _EXCERPT_LEN - 1] + "…"


def _term_pattern(term: str) -> re.Pattern[str]:
    """Case-insensitive matcher for a term.

    Word boundaries are used when the term starts/ends with a word character so that
    matching is precise for alphabetic terms (Latin and Cyrillic alike); otherwise we
    fall back to a plain escaped substring.
    """
    escaped = re.escape(term)
    prefix = r"\b" if _WORDLIKE_RE.match(term[:1]) else ""
    suffix = r"\b" if _WORDLIKE_RE.match(term[-1:]) else ""
    return re.compile(prefix + escaped + suffix, re.IGNORECASE | re.UNICODE)


def _contains(pattern: re.Pattern[str], text: str) -> bool:
    return pattern.search(text) is not None


def _build_issue(
    seg: Segment,
    title: str | None,
    content: str | None,
    kind: str,
    severity: str,
    message: str,
    term: str | None = None,
) -> ConsistencyIssue:
    return ConsistencyIssue(
        kind=kind,
        severity=severity,
        chapter_id=seg.chapter_id,
        chapter_title=title,
        segment_id=seg.id,
        segment_position=seg.position,
        message=message,
        term=term,
        source_excerpt=_excerpt(seg.source_text),
        target_excerpt=_excerpt(content or ""),
    )


def check_consistency(maker: sessionmaker[Session]) -> ConsistencyReport:
    """Run all offline checks over the open project and return a report."""
    with maker() as session:
        chapters = {c.id: c for c in session.query(Chapter).all()}
        segments = session.query(Segment).order_by(Segment.chapter_id, Segment.position).all()
        current = {
            t.segment_id: t
            for t in session.query(Translation).filter(Translation.is_current.is_(True))
        }
        glossary = session.query(GlossaryEntry).all()

    # Pre-compile glossary matchers once.
    keep_terms: list[tuple[str, re.Pattern[str]]] = []
    target_terms: list[tuple[str, str, re.Pattern[str], re.Pattern[str]]] = []
    for g in glossary:
        if not g.source.strip():
            continue
        if g.keep_original:
            keep_terms.append((g.source, _term_pattern(g.source)))
        elif g.target.strip():
            target_terms.append(
                (g.source, g.target, _term_pattern(g.source), _term_pattern(g.target))
            )

    issues: list[ConsistencyIssue] = []
    seen_source: dict[str, tuple[Segment, str]] = {}
    checked = 0

    for seg in segments:
        tr = current.get(seg.id)
        content = tr.content if tr else None
        chapter = chapters.get(seg.chapter_id)
        title = chapter.title if chapter else None

        def issue(
            kind: str,
            severity: str,
            message: str,
            *,
            term: str | None = None,
            seg: Segment = seg,
            title: str | None = title,
            content: str | None = content,
        ) -> None:
            issues.append(_build_issue(seg, title, content, kind, severity, message, term))

        # Missing output where one is expected.
        if seg.status in _TRANSLATED_STATUSES and not (content and content.strip()):
            issue("untranslated", "error", "Сегмент помечен переведённым, но перевод пуст.")
            continue

        if not (content and content.strip()):
            continue  # genuinely untranslated yet — skip the rest of the checks
        checked += 1

        # Glossary adherence.
        for term, pat in keep_terms:
            if _contains(pat, seg.source_text) and not _contains(pat, content):
                issue(
                    "glossary_keep",
                    "warning",
                    f"Термин «{term}» помечен «не переводить», но в переводе его нет.",
                    term=term,
                )
        for src, target, src_pat, tgt_pat in target_terms:
            if _contains(src_pat, seg.source_text) and not _contains(tgt_pat, content):
                issue(
                    "glossary_missing",
                    "warning",
                    f"«{src}» по словарю → «{target}», но перевод не содержит «{target}».",
                    term=src,
                )

        # Numbers preserved.
        src_nums = Counter(_NUMBER_RE.findall(seg.source_text))
        tgt_nums = Counter(_NUMBER_RE.findall(content))
        if src_nums and src_nums != tgt_nums:
            missing = sorted((src_nums - tgt_nums).elements())
            if missing:
                issue(
                    "number_mismatch",
                    "info",
                    f"Числа в оригинале отсутствуют в переводе: {', '.join(missing)}.",
                )

        # Same source text, divergent translations.
        key = seg.source_text.strip()
        if len(key) >= 12:  # ignore trivially short repeats (headings, "—", etc.)
            prev = seen_source.get(key)
            if prev is None:
                seen_source[key] = (seg, content)
            elif prev[1].strip() != content.strip():
                issue(
                    "repeated_diverges",
                    "warning",
                    f"Идентичный исходный текст переведён иначе, чем в сегменте "
                    f"#{prev[0].position} (глава {prev[0].chapter_id}).",
                )

    issues.sort(key=lambda i: (SEVERITY_ORDER.get(i.severity, 9), i.chapter_id, i.segment_position))
    counts: dict[str, int] = {"error": 0, "warning": 0, "info": 0}
    for i in issues:
        counts[i.severity] = counts.get(i.severity, 0) + 1
    return ConsistencyReport(issues=issues, segments_checked=checked, counts=counts)
