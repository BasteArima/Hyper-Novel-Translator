"""LLM-based translation QA review (Stage 4.2).

Sends batches of numbered source↔translation pairs to the model and asks for a
structured list of quality issues — lost or added content, meaning errors, wrong
pronouns/gender, tense agreement, terminology drift, untranslated leftovers.

Output contract (one line per issue):

    number | severity | category | comment

``number`` indexes the pair within the batch; ``severity`` is high/medium/low. Pairs
with no problems produce no line. Anything else on a line is ignored, so the model can
add prose around the list without breaking parsing.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy.orm import Session, sessionmaker

from hnt.db.project_models import Chapter, Segment, Translation
from hnt.providers.llm.base import DEFAULT_MAX_TOKENS, TranslationProvider
from hnt.translation.prompts import language_name

_BATCH = 12
_EXCERPT_LEN = 200
# Leading non-digit junk (bullets, brackets, spaces) before the pair number.
_NUM_RE = re.compile(r"^\D*(\d+)")
_VALID_SEVERITY = {"high", "medium", "low"}
SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}

_SYSTEM = (
    "You are a meticulous bilingual editor reviewing a {source}→{target} literary "
    "translation for quality. You are given numbered pairs: the source segment and its "
    "translation. For each pair, report real problems only:\n"
    "- lost or added content (sentences/clauses dropped or invented)\n"
    "- meaning errors / mistranslations\n"
    "- wrong pronouns or character gender\n"
    "- tense or grammatical agreement errors\n"
    "- terminology or name inconsistency\n"
    "- text left untranslated in the source language\n"
    "Output exactly one line per issue, in the form:\n"
    "number | severity | category | comment\n"
    "- number is the pair number\n"
    "- severity is one of: high, medium, low\n"
    "- category is a short tag (e.g. meaning, omission, pronoun, tense, terminology)\n"
    "- comment is one concise sentence in {target}\n"
    "If a pair is fine, output nothing for it. Do not restate the text. "
    "Output only these lines."
)


@dataclass(frozen=True)
class QaPair:
    segment_id: int
    chapter_id: int
    chapter_title: str | None
    segment_position: int
    source: str
    target: str


@dataclass(frozen=True)
class AiQaIssue:
    segment_id: int
    chapter_id: int
    chapter_title: str | None
    segment_position: int
    severity: str
    category: str
    comment: str
    source_excerpt: str
    target_excerpt: str


def _excerpt(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= _EXCERPT_LEN else text[: _EXCERPT_LEN - 1] + "…"


def load_pairs(session: Session, *, scope: str, target_id: int | None) -> list[QaPair]:
    """Collect translated source↔target pairs for the requested scope."""
    titles = {c.id: c.title for c in session.query(Chapter).all()}
    query = (
        session.query(Segment, Translation)
        .join(Translation, Translation.segment_id == Segment.id)
        .filter(Translation.is_current.is_(True))
    )
    if scope == "chapter" and target_id is not None:
        query = query.filter(Segment.chapter_id == target_id)
    query = query.order_by(Segment.chapter_id, Segment.position)

    pairs: list[QaPair] = []
    for seg, tr in query.all():
        if not (tr.content and tr.content.strip()):
            continue
        pairs.append(
            QaPair(
                segment_id=seg.id,
                chapter_id=seg.chapter_id,
                chapter_title=titles.get(seg.chapter_id),
                segment_position=seg.position,
                source=seg.source_text,
                target=tr.content,
            )
        )
    return pairs


def _render_batch(batch: list[QaPair]) -> str:
    blocks = []
    for n, p in enumerate(batch, start=1):
        blocks.append(f"[{n}] SOURCE: {p.source}\n[{n}] TRANSLATION: {p.target}")
    return "\n\n".join(blocks)


def parse_issue_lines(text: str, batch: list[QaPair]) -> list[AiQaIssue]:
    issues: list[AiQaIssue] = []
    for line in text.splitlines():
        if "|" not in line:
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) < 4:
            continue
        match = _NUM_RE.match(parts[0])
        if match is None:
            continue
        idx = int(match.group(1))
        if not 1 <= idx <= len(batch):
            continue
        pair = batch[idx - 1]
        severity = parts[1].lower()
        if severity not in _VALID_SEVERITY:
            severity = "medium"
        category = parts[2] or "general"
        comment = parts[3]
        if not comment:
            continue
        issues.append(
            AiQaIssue(
                segment_id=pair.segment_id,
                chapter_id=pair.chapter_id,
                chapter_title=pair.chapter_title,
                segment_position=pair.segment_position,
                severity=severity,
                category=category,
                comment=comment,
                source_excerpt=_excerpt(pair.source),
                target_excerpt=_excerpt(pair.target),
            )
        )
    return issues


async def review_translations(
    *,
    maker: sessionmaker[Session],
    provider: TranslationProvider,
    model: str,
    source_lang: str,
    target_lang: str,
    scope: str,
    target_id: int | None,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    on_progress: Callable[[int, int, int], None],
    is_cancelled: Callable[[], bool],
) -> list[AiQaIssue]:
    """Review translated segments via the LLM and return found issues.

    ``on_progress(done, total, issues_found)`` is called after each batch.
    """
    with maker() as session:
        pairs = load_pairs(session, scope=scope, target_id=target_id)

    total = len(pairs)
    on_progress(0, total, 0)
    system = _SYSTEM.format(source=language_name(source_lang), target=language_name(target_lang))

    issues: list[AiQaIssue] = []
    for start in range(0, total, _BATCH):
        if is_cancelled():
            break
        batch = pairs[start : start + _BATCH]
        result = await provider.complete(
            system=system,
            user=_render_batch(batch),
            model=model,
            max_tokens=max_tokens,
        )
        issues.extend(parse_issue_lines(result.text, batch))
        on_progress(min(start + _BATCH, total), total, len(issues))

    issues.sort(key=lambda i: (SEVERITY_ORDER.get(i.severity, 9), i.chapter_id, i.segment_position))
    return issues
