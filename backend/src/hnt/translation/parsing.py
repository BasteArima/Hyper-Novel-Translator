"""Parse a model's numbered translation response back into per-segment text."""

from __future__ import annotations

import re

_MARKER = re.compile(r"^\s*\[(\d+)\]\s?(.*)$")


def parse_numbered(text: str, expected_count: int) -> list[str] | None:
    """Parse ``[1] ... [2] ...`` output into ``expected_count`` strings.

    Returns ``None`` if the output can't be aligned (missing markers), so the
    caller can fall back to per-segment translation.
    """
    collected: dict[int, list[str]] = {}
    current: int | None = None
    for line in text.splitlines():
        match = _MARKER.match(line)
        if match:
            current = int(match.group(1))
            collected.setdefault(current, []).append(match.group(2))
        elif current is not None:
            collected[current].append(line)

    if not collected:
        return None
    result: list[str] = []
    for index in range(1, expected_count + 1):
        if index not in collected:
            return None
        result.append("\n".join(collected[index]).strip())
    return result
