"""Translate a single segment with several provider/model combinations at once.

Builds the same context the normal runner would use for that segment (glossary,
character voices, style, prior-chapter summary, a few preceding translated pairs),
then runs every requested variant concurrently so the user can compare and pick.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

from sqlalchemy.orm import Session, sessionmaker

from hnt.db.project_models import (
    Chapter,
    CharacterCard,
    GlossaryEntry,
    Project,
    Segment,
    Translation,
    TranslationMemory,
)
from hnt.providers.llm.base import DEFAULT_MAX_TOKENS
from hnt.providers.llm.factory import build_provider
from hnt.providers.service import get_provider_secret
from hnt.translation.context import (
    BuildContext,
    CharacterContext,
    GlossaryItem,
    PriorPair,
    SegmentInput,
    TMEntry,
    build_translation_request,
)
from hnt.translation.parsing import parse_numbered
from hnt.translation.pricing import estimate_cost

_PRIOR_PAIRS = 4


class SegmentNotFoundError(Exception):
    """No segment with the given id in the open project."""


@dataclass(frozen=True)
class VariantSpec:
    provider_id: int
    model: str


@dataclass(frozen=True)
class VariantResult:
    provider_id: int
    provider_label: str
    model: str
    text: str
    prompt_tokens: int
    completion_tokens: int
    cost: float
    error: str | None


def _build_context(session: Session, segment: Segment) -> tuple[BuildContext, SegmentInput]:
    project = session.query(Project).first()
    assert project is not None
    chapter = session.get(Chapter, segment.chapter_id)
    assert chapter is not None

    # Prior summaries of earlier chapters.
    summary_rows = (
        session.query(Chapter.summary)
        .filter(Chapter.position < chapter.position, Chapter.summary.isnot(None))
        .order_by(Chapter.position)
        .all()
    )
    summaries = [r[0] for r in summary_rows if r[0]]
    summary = "\n\n".join(summaries) if summaries else None

    # A few preceding translated pairs in the same chapter, for local continuity.
    prior_rows = (
        session.query(Segment.source_text, Translation.content)
        .join(Translation, Translation.segment_id == Segment.id)
        .filter(
            Segment.chapter_id == chapter.id,
            Segment.position < segment.position,
            Translation.is_current.is_(True),
        )
        .order_by(Segment.position.desc())
        .limit(_PRIOR_PAIRS)
        .all()
    )
    prior_pairs = [PriorPair(source=src, target=tgt) for src, tgt in reversed(prior_rows) if tgt]

    tm_entries = [
        TMEntry(source=e.source, target=e.target) for e in session.query(TranslationMemory).all()
    ]
    glossary_items = [
        GlossaryItem(source=g.source, target=g.target, keep_original=g.keep_original)
        for g in session.query(GlossaryEntry).all()
    ]
    characters = [
        CharacterContext(
            name=c.name,
            aliases=tuple(c.aliases),
            gender=c.gender,
            age=c.age,
            speech=c.speech,
            personality=c.personality,
        )
        for c in session.query(CharacterCard).all()
    ]

    ctx = BuildContext(
        source_lang=project.source_lang,
        target_lang=project.target_lang,
        mode=project.translation_mode,
        style_params=dict(project.style_params),
        style_profile=dict(project.style_profile),
        summary=summary,
        prior_pairs=prior_pairs,
        tm_entries=tm_entries,
        glossary=glossary_items,
        characters=characters,
    )
    return ctx, SegmentInput(position=segment.position, text=segment.source_text)


async def _run_variant(
    ctx: BuildContext, seg_input: SegmentInput, spec: VariantSpec
) -> VariantResult:
    label = str(spec.provider_id)
    try:
        info, secret = get_provider_secret(spec.provider_id)
        label = str(info.provider_type)
        provider = build_provider(info.provider_type, api_key=secret, base_url=info.base_url)
        request = build_translation_request(ctx, [seg_input])
        result = await provider.complete(
            system=request.system,
            user=request.user,
            model=spec.model,
            max_tokens=DEFAULT_MAX_TOKENS,
        )
        parsed = parse_numbered(result.text, 1)
        text = parsed[0] if parsed else result.text.strip()
        cost = estimate_cost(spec.model, result.usage.prompt_tokens, result.usage.completion_tokens)
        return VariantResult(
            provider_id=spec.provider_id,
            provider_label=label,
            model=spec.model,
            text=text,
            prompt_tokens=result.usage.prompt_tokens,
            completion_tokens=result.usage.completion_tokens,
            cost=cost,
            error=None,
        )
    except Exception as exc:  # noqa: BLE001 — report per-variant, don't fail the whole compare
        return VariantResult(
            provider_id=spec.provider_id,
            provider_label=label,
            model=spec.model,
            text="",
            prompt_tokens=0,
            completion_tokens=0,
            cost=0.0,
            error=str(exc),
        )


async def compare_segment(
    maker: sessionmaker[Session], *, segment_id: int, variants: list[VariantSpec]
) -> list[VariantResult]:
    """Translate one segment with every variant concurrently; preserves input order."""
    with maker() as session:
        segment = session.get(Segment, segment_id)
        if segment is None:
            raise SegmentNotFoundError(str(segment_id))
        ctx, seg_input = _build_context(session, segment)

    results = await asyncio.gather(*(_run_variant(ctx, seg_input, v) for v in variants))
    return list(results)
