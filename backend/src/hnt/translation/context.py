"""Context Builder: assemble the system + user prompt for a batch of segments.

Stable persona/rules go in the system prompt; volatile book context (glossary
slice, rolling summary, recent translated pairs, the source batch) goes in the
user message. Context is trimmed to a token budget — the source batch is never
trimmed; summary and prior pairs are dropped first.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from hnt.translation.prompts import build_system_prompt


@dataclass(frozen=True)
class SegmentInput:
    position: int
    text: str


@dataclass(frozen=True)
class TMEntry:
    source: str
    target: str


@dataclass(frozen=True)
class GlossaryItem:
    source: str
    target: str
    keep_original: bool = False


@dataclass(frozen=True)
class CharacterContext:
    name: str
    aliases: tuple[str, ...] = ()
    gender: str | None = None
    age: str | None = None
    speech: str | None = None
    personality: str | None = None


@dataclass(frozen=True)
class PriorPair:
    source: str
    target: str


@dataclass
class BuildContext:
    source_lang: str
    target_lang: str
    mode: str
    style_params: dict[str, object] = field(default_factory=dict)
    style_profile: dict[str, object] = field(default_factory=dict)
    summary: str | None = None
    prior_pairs: list[PriorPair] = field(default_factory=list)
    tm_entries: list[TMEntry] = field(default_factory=list)
    glossary: list[GlossaryItem] = field(default_factory=list)
    characters: list[CharacterContext] = field(default_factory=list)
    context_token_budget: int = 12000


@dataclass(frozen=True)
class TranslationRequest:
    system: str
    user: str
    segment_count: int


def estimate_tokens(text: str) -> int:
    """Rough offline token estimate (~4 chars/token) for budgeting decisions."""
    return max(1, len(text) // 4)


def relevant_tm(entries: list[TMEntry], segments: list[SegmentInput]) -> list[TMEntry]:
    """Keep only TM entries whose source appears in the batch."""
    haystack = "\n".join(s.text for s in segments).lower()
    return [e for e in entries if e.source.lower() in haystack]


def relevant_glossary(
    items: list[GlossaryItem], segments: list[SegmentInput]
) -> list[GlossaryItem]:
    """Keep only glossary items whose source appears in the batch."""
    haystack = "\n".join(s.text for s in segments).lower()
    return [g for g in items if g.source.lower() in haystack]


def relevant_characters(
    characters: list[CharacterContext], segments: list[SegmentInput]
) -> list[CharacterContext]:
    """Keep characters whose name or any alias appears in the batch."""
    haystack = "\n".join(s.text for s in segments).lower()
    result: list[CharacterContext] = []
    for character in characters:
        names = [character.name, *character.aliases]
        if any(n.lower() in haystack for n in names if n):
            result.append(character)
    return result


def _character_line(character: CharacterContext) -> str:
    bits = []
    meta = ", ".join(b for b in (character.gender, character.age) if b)
    head = f"{character.name}" + (f" ({meta})" if meta else "")
    if character.speech:
        bits.append(f"speech: {character.speech}")
    if character.personality:
        bits.append(f"personality: {character.personality}")
    detail = "; ".join(bits)
    return f"- {head}" + (f" — {detail}" if detail else "")


def _numbered_batch(segments: list[SegmentInput]) -> str:
    return "\n\n".join(f"[{i}] {s.text}" for i, s in enumerate(segments, start=1))


def build_translation_request(
    ctx: BuildContext, segments: list[SegmentInput]
) -> TranslationRequest:
    system = build_system_prompt(
        source_lang=ctx.source_lang,
        target_lang=ctx.target_lang,
        mode=ctx.mode,
        style_params=ctx.style_params,
        style_profile=ctx.style_profile,
    )

    batch_block = (
        "Translate the following segments, preserving the [N] numbering. "
        "Return only the translations in the format `[N] text`.\n\n" + _numbered_batch(segments)
    )
    # Glossary takes priority over translation memory; "keep verbatim" listed apart.
    gloss = relevant_glossary(ctx.glossary, segments)
    covered = {g.source.lower() for g in gloss}
    keep = [g.source for g in gloss if g.keep_original]
    translated = [f"- {g.source} → {g.target}" for g in gloss if g.target and not g.keep_original]
    translated += [
        f"- {e.source} → {e.target}"
        for e in relevant_tm(ctx.tm_entries, segments)
        if e.source.lower() not in covered
    ]
    parts: list[str] = []
    if translated:
        parts.append("## Glossary (use these translations exactly)\n" + "\n".join(translated))
    if keep:
        parts.append("## Keep verbatim — do not translate\n" + ", ".join(keep))
    glossary_block = "\n\n".join(parts) + "\n\n" if parts else ""

    chars = relevant_characters(ctx.characters, segments)
    character_block = ""
    if chars:
        lines = "\n".join(_character_line(c) for c in chars)
        character_block = (
            "## Character voices (preserve each character's manner of speech)\n" + lines + "\n\n"
        )

    # Mandatory parts first; spend the rest of the budget on summary + prior pairs.
    mandatory = glossary_block + character_block + batch_block
    remaining = ctx.context_token_budget - estimate_tokens(mandatory)

    summary_block = ""
    if ctx.summary and remaining > 0:
        summary_text = ctx.summary
        cap = max(0, (remaining * 4) // 2)  # at most ~half the remaining budget
        if len(summary_text) > cap:
            summary_text = summary_text[:cap].rstrip() + "…"
        if summary_text:
            summary_block = "## Summary of previous chapters\n" + summary_text + "\n\n"
            remaining -= estimate_tokens(summary_block)

    prior_block = ""
    if ctx.prior_pairs and remaining > 0:
        chosen: list[PriorPair] = []
        for pair in reversed(ctx.prior_pairs):  # newest first
            entry = f"{pair.source} → {pair.target}"
            cost = estimate_tokens(entry)
            if cost > remaining:
                break
            chosen.append(pair)
            remaining -= cost
        if chosen:
            lines = "\n".join(f"{p.source} → {p.target}" for p in reversed(chosen))
            prior_block = (
                "## Recently translated passages (keep terminology consistent)\n" + lines + "\n\n"
            )

    user = summary_block + glossary_block + character_block + prior_block + batch_block
    return TranslationRequest(system=system, user=user, segment_count=len(segments))
