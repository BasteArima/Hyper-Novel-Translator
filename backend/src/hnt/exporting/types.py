"""Shared types for exporters."""

from __future__ import annotations

# Format-agnostic intermediate: ordered (chapter_title, [paragraph_text]) per chapter.
Book = list[tuple[str | None, list[str]]]
