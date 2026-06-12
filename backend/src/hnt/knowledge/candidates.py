"""Offline candidate-entity detection: capitalized sequences + frequency.

A cheap prefilter so the LLM extraction pass only classifies a bounded set of
likely entities. Heuristic: collect capitalized word sequences; ignore a single
capitalized word that only ever appears sentence-initially (drops "The"/"She"
noise), keep multiword sequences and words seen ``min_freq``+ times.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

_CAP = re.compile(r"[A-ZА-ЯЁ][\w'’\-]*(?:\s+[A-ZА-ЯЁ][\w'’\-]*)*")
_SENTENCE_END = ".!?:;…»\"'—\n\r\t([{"


@dataclass(frozen=True)
class Candidate:
    text: str
    frequency: int


def _is_sentence_initial(text: str, start: int) -> bool:
    prev = text[:start].rstrip(" \t")
    return not prev or prev[-1] in _SENTENCE_END


def extract_candidates(
    text: str, *, min_freq: int = 2, max_candidates: int = 150
) -> list[Candidate]:
    counts: Counter[str] = Counter()
    for match in _CAP.finditer(text):
        token = match.group(0).strip()
        if not token:
            continue
        single = " " not in token
        # Skip single capitalized words at sentence start (likely not a name here).
        if single and _is_sentence_initial(text, match.start()):
            continue
        counts[token] += 1

    candidates: list[Candidate] = []
    for token, freq in counts.items():
        single = " " not in token
        if single and freq < min_freq:
            continue
        candidates.append(Candidate(text=token, frequency=freq))

    candidates.sort(key=lambda c: (-c.frequency, c.text))
    return candidates[:max_candidates]
