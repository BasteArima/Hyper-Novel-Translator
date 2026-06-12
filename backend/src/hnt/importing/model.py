"""Format-agnostic parsed-book structures produced by importers."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ParsedSegment:
    kind: str  # SegmentKind value
    text: str


@dataclass
class ParsedChapter:
    title: str | None
    segments: list[ParsedSegment] = field(default_factory=list)


@dataclass
class ParsedBook:
    chapters: list[ParsedChapter] = field(default_factory=list)

    @property
    def segment_count(self) -> int:
        return sum(len(c.segments) for c in self.chapters)
