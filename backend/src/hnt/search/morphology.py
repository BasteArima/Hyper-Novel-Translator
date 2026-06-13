"""Russian morphology helper (pymorphy3): expand a word to all its forms.

Used so a search for one word matches every inflected form (cases, numbers…). Loaded
lazily and cached; if pymorphy3 is unavailable the caller falls back to literal search.
"""

from __future__ import annotations

import re
from functools import cache

_WORD_RE = re.compile(r"^\w+$", re.UNICODE)


@cache
def _analyzer() -> object | None:
    try:
        import pymorphy3  # type: ignore[import-untyped]

        analyzer: object = pymorphy3.MorphAnalyzer()
        return analyzer
    except Exception:  # noqa: BLE001 — dictionaries missing / import error
        return None


def is_available() -> bool:
    return _analyzer() is not None


def word_forms(word: str) -> set[str]:
    """All inflected forms of ``word`` (lowercased). Empty if morphology is unavailable
    or the token isn't a single word."""
    analyzer = _analyzer()
    if analyzer is None or not _WORD_RE.match(word):
        return set()
    forms: set[str] = set()
    for parse in analyzer.parse(word):  # type: ignore[attr-defined]
        for form in parse.lexeme:
            forms.add(form.word.lower())
    forms.add(word.lower())
    return forms
