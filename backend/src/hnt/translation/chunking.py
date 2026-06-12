"""Group consecutive segments into batches that fit a token budget."""

from __future__ import annotations

from hnt.translation.context import SegmentInput, estimate_tokens


def chunk_segments(segments: list[SegmentInput], max_tokens: int) -> list[list[SegmentInput]]:
    """Pack segments greedily into batches under ``max_tokens``.

    A single segment larger than the budget becomes its own batch.
    """
    batches: list[list[SegmentInput]] = []
    current: list[SegmentInput] = []
    current_tokens = 0
    for segment in segments:
        tokens = estimate_tokens(segment.text)
        if current and current_tokens + tokens > max_tokens:
            batches.append(current)
            current = []
            current_tokens = 0
        current.append(segment)
        current_tokens += tokens
    if current:
        batches.append(current)
    return batches
