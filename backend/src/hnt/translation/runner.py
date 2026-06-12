"""Execute a translation run over a project's segments, persisting results."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from hnt.db.project_models import (
    Chapter,
    CharacterCard,
    GlossaryEntry,
    Project,
    RunStatus,
    Segment,
    SegmentStatus,
    Translation,
    TranslationMemory,
    TranslationRun,
    Version,
)
from hnt.providers.llm.base import TranslationProvider
from hnt.translation.chunking import chunk_segments
from hnt.translation.context import (
    BuildContext,
    CharacterContext,
    GlossaryItem,
    PriorPair,
    SegmentInput,
    TMEntry,
)
from hnt.translation.engine import translate_batch
from hnt.translation.pricing import estimate_cost
from hnt.translation.summary import generate_chapter_summary


@dataclass
class RunConfig:
    model: str
    provider_name: str | None = None
    batch_token_budget: int = 3000
    context_token_budget: int = 12000
    prior_pairs_count: int = 6
    temperature: float | None = None
    generate_summaries: bool = True


@dataclass
class RunUpdate:
    status: str
    segments_total: int
    segments_done: int
    prompt_tokens: int
    completion_tokens: int
    cost: float
    current_chapter_id: int | None = None
    error: str | None = None


@dataclass
class _Accum:
    total: int = 0
    done: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost: float = 0.0
    recent: list[PriorPair] = field(default_factory=list)


ProgressFn = Callable[[RunUpdate], None]
CancelFn = Callable[[], bool]


def _split_tokens(total: int, parts: int) -> list[int]:
    base, rem = divmod(total, parts)
    return [base + (1 if i < rem else 0) for i in range(parts)]


def _load_chapter_groups(
    session: Session, scope: str, target_id: int | None
) -> list[tuple[Chapter, list[Segment]]]:
    if scope == "segment":
        segment = session.get(Segment, target_id)
        if segment is None:
            return []
        chapter = session.get(Chapter, segment.chapter_id)
        assert chapter is not None
        return [(chapter, [segment])]

    if scope == "chapter":
        chapter = session.get(Chapter, target_id)
        if chapter is None:
            return []
        chapters = [chapter]
    else:  # book
        chapters = list(session.query(Chapter).order_by(Chapter.position).all())

    groups: list[tuple[Chapter, list[Segment]]] = []
    for chapter in chapters:
        segments = list(
            session.query(Segment)
            .filter(Segment.chapter_id == chapter.id)
            .order_by(Segment.position)
            .all()
        )
        groups.append((chapter, segments))
    return groups


def _prior_chapters_summary(session: Session, position: int) -> str | None:
    rows = (
        session.query(Chapter.summary)
        .filter(Chapter.position < position, Chapter.summary.isnot(None))
        .order_by(Chapter.position)
        .all()
    )
    summaries = [r[0] for r in rows if r[0]]
    return "\n\n".join(summaries) if summaries else None


def _set_translation(
    session: Session,
    segment: Segment,
    *,
    content: str,
    config: RunConfig,
    run_id: int,
    prompt_tokens: int,
    completion_tokens: int,
) -> None:
    cost = estimate_cost(config.model, prompt_tokens, completion_tokens)
    current = (
        session.query(Translation)
        .filter(Translation.segment_id == segment.id, Translation.is_current.is_(True))
        .one_or_none()
    )
    if current is None:
        current = Translation(segment_id=segment.id, is_current=True)
        session.add(current)
    elif current.content:
        next_no = (
            session.query(func.coalesce(func.max(Version.version_no), 0))
            .filter(Version.translation_id == current.id)
            .scalar()
        ) + 1
        session.add(Version(translation_id=current.id, version_no=next_no, content=current.content))
    current.content = content
    current.provider = config.provider_name
    current.model = config.model
    current.prompt_tokens = prompt_tokens
    current.completion_tokens = completion_tokens
    current.cost = cost
    current.run_id = run_id
    segment.status = SegmentStatus.TRANSLATED.value


async def execute_run(
    *,
    maker: sessionmaker[Session],
    provider: TranslationProvider,
    scope: str,
    target_id: int | None,
    config: RunConfig,
    run_id: int,
    progress: ProgressFn,
    is_cancelled: CancelFn,
) -> RunUpdate:
    """Run translation to completion (or cancellation). Returns the final update."""
    accum = _Accum()

    with maker() as session:
        groups = _load_chapter_groups(session, scope, target_id)
        accum.total = sum(len(segs) for _, segs in groups)
        project = session.query(Project).first()
        assert project is not None
        source_lang, target_lang = project.source_lang, project.target_lang
        mode, style_params = project.translation_mode, dict(project.style_params)
        style_profile = dict(project.style_profile)
        tm_entries = [
            TMEntry(source=e.source, target=e.target)
            for e in session.query(TranslationMemory).all()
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
        _update_run_row(session, run_id, RunStatus.RUNNING, accum)
        session.commit()
        progress(_to_update(RunStatus.RUNNING.value, accum))

        for chapter, segments in groups:
            if is_cancelled():
                return _finalize(session, run_id, RunStatus.CANCELLED, accum, progress)

            summary = _prior_chapters_summary(session, chapter.position)
            inputs = [SegmentInput(position=s.position, text=s.source_text) for s in segments]
            by_position = {s.position: s for s in segments}

            for batch in chunk_segments(inputs, config.batch_token_budget):
                if is_cancelled():
                    return _finalize(session, run_id, RunStatus.CANCELLED, accum, progress)

                ctx = BuildContext(
                    source_lang=source_lang,
                    target_lang=target_lang,
                    mode=mode,
                    style_params=style_params,
                    style_profile=style_profile,
                    summary=summary,
                    prior_pairs=accum.recent[-config.prior_pairs_count :],
                    tm_entries=tm_entries,
                    glossary=glossary_items,
                    characters=characters,
                    context_token_budget=config.context_token_budget,
                )
                result = await translate_batch(
                    provider,
                    ctx,
                    batch,
                    model=config.model,
                    temperature=config.temperature,
                )

                ptok_split = _split_tokens(result.prompt_tokens, len(batch))
                ctok_split = _split_tokens(result.completion_tokens, len(batch))
                for i, seg_input in enumerate(batch):
                    seg = by_position[seg_input.position]
                    text = result.translations[i]
                    _set_translation(
                        session,
                        seg,
                        content=text,
                        config=config,
                        run_id=run_id,
                        prompt_tokens=ptok_split[i],
                        completion_tokens=ctok_split[i],
                    )
                    accum.recent.append(PriorPair(source=seg_input.text, target=text))
                    accum.done += 1

                accum.prompt_tokens += result.prompt_tokens
                accum.completion_tokens += result.completion_tokens
                accum.cost += estimate_cost(
                    config.model, result.prompt_tokens, result.completion_tokens
                )
                _update_run_row(session, run_id, RunStatus.RUNNING, accum)
                session.commit()
                progress(_to_update(RunStatus.RUNNING.value, accum, chapter.id))

            if config.generate_summaries and segments:
                await _maybe_summarize(session, provider, chapter, target_lang, config, accum)

        return _finalize(session, run_id, RunStatus.COMPLETED, accum, progress)


async def _maybe_summarize(
    session: Session,
    provider: TranslationProvider,
    chapter: Chapter,
    target_lang: str,
    config: RunConfig,
    accum: _Accum,
) -> None:
    translated = (
        session.execute(
            select(Translation.content)
            .join(Segment, Translation.segment_id == Segment.id)
            .where(Segment.chapter_id == chapter.id, Translation.is_current.is_(True))
            .order_by(Segment.position)
        )
        .scalars()
        .all()
    )
    body = "\n\n".join(t for t in translated if t)
    if not body.strip():
        return
    summary, ptok, ctok = await generate_chapter_summary(
        provider, body, target_lang=target_lang, model=config.model
    )
    if summary:
        chapter.summary = summary
        accum.prompt_tokens += ptok
        accum.completion_tokens += ctok
        accum.cost += estimate_cost(config.model, ptok, ctok)
        session.commit()


def _to_update(
    status: str, accum: _Accum, chapter_id: int | None = None, error: str | None = None
) -> RunUpdate:
    return RunUpdate(
        status=status,
        segments_total=accum.total,
        segments_done=accum.done,
        prompt_tokens=accum.prompt_tokens,
        completion_tokens=accum.completion_tokens,
        cost=accum.cost,
        current_chapter_id=chapter_id,
        error=error,
    )


def _update_run_row(session: Session, run_id: int, status: RunStatus, accum: _Accum) -> None:
    run = session.get(TranslationRun, run_id)
    if run is None:
        return
    run.status = status.value
    run.segments_total = accum.total
    run.segments_done = accum.done
    run.prompt_tokens = accum.prompt_tokens
    run.completion_tokens = accum.completion_tokens
    run.cost = accum.cost


def _finalize(
    session: Session,
    run_id: int,
    status: RunStatus,
    accum: _Accum,
    progress: ProgressFn,
) -> RunUpdate:
    _update_run_row(session, run_id, status, accum)
    session.commit()
    update = _to_update(status.value, accum)
    progress(update)
    return update
