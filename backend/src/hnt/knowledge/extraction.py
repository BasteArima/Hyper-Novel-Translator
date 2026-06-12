"""LLM entity extraction: classify candidate terms and propose translations."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy.orm import Session, sessionmaker

from hnt.db.project_models import EntityType, KnowledgeEntity, Segment
from hnt.knowledge.candidates import extract_candidates
from hnt.knowledge.service import add_entity
from hnt.providers.llm.base import DEFAULT_MAX_TOKENS, TranslationProvider
from hnt.translation.prompts import language_name

_VALID_TYPES = {t.value for t in EntityType}
_BATCH = 25
_MARKERS = " \t-–—•.)0123456789]["

_SYSTEM = (
    "You build a translation glossary for a book. For each candidate term, output "
    "exactly one line in the form:\n"
    "name | type | translation\n"
    "- type is one of: character, place, org, term, item, magic, event, world\n"
    "- translation is the term rendered in {language} (leave empty to keep the original)\n"
    "Keep `name` exactly as given. Output only these lines and nothing else."
)


@dataclass(frozen=True)
class ParsedEntity:
    name: str
    type: str
    translation: str


def parse_entity_lines(text: str) -> list[ParsedEntity]:
    parsed: list[ParsedEntity] = []
    for line in text.splitlines():
        if "|" not in line:
            continue
        parts = [p.strip() for p in line.split("|")]
        name = parts[0].lstrip(_MARKERS).strip()
        if not name:
            continue
        etype = parts[1].lower() if len(parts) >= 2 else ""
        translation = parts[2] if len(parts) >= 3 else ""
        parsed.append(ParsedEntity(name=name, type=etype, translation=translation))
    return parsed


def _book_text(session: Session) -> str:
    rows = session.query(Segment.source_text).order_by(Segment.chapter_id, Segment.position).all()
    return "\n".join(r[0] for r in rows)


async def extract_entities(
    *,
    maker: sessionmaker[Session],
    provider: TranslationProvider,
    model: str,
    target_lang: str,
    max_candidates: int = 150,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    on_progress: Callable[[int, int], None],
    is_cancelled: Callable[[], bool],
) -> int:
    """Detect candidates, classify them via the LLM, write KnowledgeEntity rows
    (approved=False). Returns the number of entities written."""
    with maker() as session:
        text = _book_text(session)
        existing = {r[0].lower() for r in session.query(KnowledgeEntity.name).all()}

    candidates = [
        c
        for c in extract_candidates(text, max_candidates=max_candidates)
        if c.text.lower() not in existing
    ]
    by_name = {c.text.lower(): c for c in candidates}
    total = len(candidates)
    on_progress(0, total)

    system = _SYSTEM.format(language=language_name(target_lang))
    written = 0
    for start in range(0, total, _BATCH):
        if is_cancelled():
            break
        batch = candidates[start : start + _BATCH]
        result = await provider.complete(
            system=system,
            user="\n".join(c.text for c in batch),
            model=model,
            max_tokens=max_tokens,
        )
        for item in parse_entity_lines(result.text):
            key = item.name.lower()
            candidate = by_name.pop(key, None)
            if candidate is None:
                continue
            entity_type = item.type if item.type in _VALID_TYPES else EntityType.TERM.value
            add_entity(
                maker,
                entity_type=entity_type,
                name=candidate.text,
                proposed_target=item.translation,
                frequency=candidate.frequency,
                approved=False,
            )
            written += 1
        on_progress(min(start + _BATCH, total), total)
    return written
