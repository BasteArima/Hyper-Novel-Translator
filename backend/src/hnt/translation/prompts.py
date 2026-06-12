"""System-prompt construction for literary translation.

The instruction is written in English (it steers translation into any target
language reliably) and faithfully encodes the project's required behavior. Mode
and style directives are appended.
"""

from __future__ import annotations

from hnt.db.project_models import TranslationMode

_LANG_NAMES = {
    "en": "English",
    "ru": "Russian",
    "uk": "Ukrainian",
    "de": "German",
    "fr": "French",
    "es": "Spanish",
    "it": "Italian",
    "ja": "Japanese",
    "zh": "Chinese",
    "ko": "Korean",
    "pt": "Portuguese",
    "pl": "Polish",
}


def language_name(code: str) -> str:
    return _LANG_NAMES.get(code.lower(), code)


_BASE = (
    "You are a professional literary translator translating from {source} to {target}. "
    "Translate like an experienced translator of literary fiction. Preserve the meaning, "
    "the author's style, the atmosphere of the work, each character's voice, and the "
    "emotional coloring of the text. Use the project's approved glossary and the book's "
    "knowledge base. Do not change proper names or established terms unnecessarily, and "
    "keep them consistent across the entire book. Take into account the context of "
    "previous chapters and already-translated passages. Do not shorten, retell, or "
    "simplify the text. The result must read like a professional literary translation "
    "prepared for publication."
)

_MODE_DIRECTIVES = {
    TranslationMode.LITERAL: (
        "Mode: literal. Stay as close to the source wording and structure as possible "
        "while remaining grammatical."
    ),
    TranslationMode.LITERARY: (
        "Mode: literary. Aim for a high-quality artistic text in the target language; "
        "adapt phrasing for natural flow without losing meaning or nuance."
    ),
    TranslationMode.PUBLISHING: (
        "Mode: publishing. Produce polished, publication-ready prose with idiomatic, "
        "fluent phrasing suitable for a printed edition."
    ),
    TranslationMode.AUTHOR: (
        "Mode: author. Maximize fidelity to the author's individual style, rhythm, and "
        "voice, even at the cost of literal word choice."
    ),
    TranslationMode.CUSTOM: "",
}

# Style sliders (0-100) rendered as directives when set away from neutral (50).
_STYLE_LABELS = {
    "literariness": ("plainer, more direct prose", "richer, more literary prose"),
    "adaptation": ("minimal cultural adaptation", "stronger cultural adaptation"),
    "emotionality": ("restrained emotional tone", "heightened emotional tone"),
    "formality": ("more informal register", "more formal register"),
    "humor": ("downplay humor", "preserve and convey humor fully"),
    "metaphors": ("simplify metaphors", "preserve metaphors and imagery"),
    "slang": ("neutralize slang", "render slang vividly"),
}


def render_style_directives(style_params: dict[str, object]) -> str:
    directives: list[str] = []
    for key, (low, high) in _STYLE_LABELS.items():
        value = style_params.get(key)
        if not isinstance(value, int | float):
            continue
        if value <= 35:
            directives.append(low)
        elif value >= 65:
            directives.append(high)
    if not directives:
        return ""
    return "Style preferences: " + "; ".join(directives) + "."


def build_system_prompt(
    *,
    source_lang: str,
    target_lang: str,
    mode: str,
    style_params: dict[str, object],
    style_profile: dict[str, object] | None = None,
) -> str:
    parts = [_BASE.format(source=language_name(source_lang), target=language_name(target_lang))]
    try:
        directive = _MODE_DIRECTIVES[TranslationMode(mode)]
    except ValueError:
        directive = ""
    if directive:
        parts.append(directive)
    style = render_style_directives(style_params)
    if style:
        parts.append(style)
    summary = (style_profile or {}).get("summary")
    if isinstance(summary, str) and summary.strip():
        parts.append(
            "Detected style profile (keep consistent across the whole book): " + summary.strip()
        )
    parts.append(
        "Output only the translation. Preserve the [N] numbering exactly, one entry per "
        "source segment, in the same order, with no commentary or extra text."
    )
    return " ".join(parts)
