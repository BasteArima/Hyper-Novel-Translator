"""OCR engine interface and a rendered-page value type."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


class OcrError(Exception):
    """An OCR engine is unavailable or failed to process an image."""


@dataclass(frozen=True)
class PageImage:
    """A rendered page: PNG-encoded bytes plus its 1-based page number."""

    number: int
    png: bytes


@runtime_checkable
class OcrEngine(Protocol):
    """Recognize text from a single rendered page image."""

    name: str

    def is_available(self) -> bool:
        """True if this engine's dependencies/binaries are importable on this machine."""
        ...

    def recognize(self, png: bytes, *, lang: str) -> str:
        """Return recognized text for one page image (``lang`` is an ISO code)."""
        ...
