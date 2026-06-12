"""Concrete OCR engines. All third-party imports are lazy and optional."""

from __future__ import annotations

import importlib.util
import io
from typing import Any

from hnt.ocr.base import OcrError

# RapidOCR exposes language by model set; Tesseract uses 3-letter codes. We map the
# project's ISO-639-1 language to each engine's expectation where needed.
_TESSERACT_LANG = {
    "en": "eng",
    "ru": "rus",
    "de": "deu",
    "fr": "fra",
    "es": "spa",
    "it": "ita",
    "pt": "por",
    "uk": "ukr",
    "pl": "pol",
    "zh": "chi_sim",
    "ja": "jpn",
    "ko": "kor",
}


def _installed(module: str) -> bool:
    return importlib.util.find_spec(module) is not None


class RapidOcrEngine:
    """RapidOCR (PaddleOCR ONNX models) — bundled, offline, Apache-2.0."""

    name = "rapidocr"

    def __init__(self) -> None:
        self._engine: Any | None = None

    def is_available(self) -> bool:
        return _installed("rapidocr_onnxruntime")

    def _get(self) -> Any:
        if self._engine is None:
            from rapidocr_onnxruntime import RapidOCR

            self._engine = RapidOCR()
        return self._engine

    def recognize(self, png: bytes, *, lang: str) -> str:
        if not self.is_available():
            raise OcrError("RapidOCR не установлен (extra 'ocr').")
        import numpy as np
        from PIL import Image

        image = Image.open(io.BytesIO(png)).convert("RGB")
        result, _elapsed = self._get()(np.asarray(image))
        if not result:
            return ""
        # result rows: [box, text, score]; keep document order.
        return "\n".join(str(row[1]) for row in result)


class TesseractEngine:
    """Tesseract via pytesseract — used if the binary is installed."""

    name = "tesseract"

    def is_available(self) -> bool:
        if not _installed("pytesseract"):
            return False
        try:
            import pytesseract

            pytesseract.get_tesseract_version()
            return True
        except Exception:  # noqa: BLE001 — binary missing/misconfigured
            return False

    def recognize(self, png: bytes, *, lang: str) -> str:
        if not _installed("pytesseract"):
            raise OcrError("pytesseract не установлен (extra 'ocr').")
        import pytesseract
        from PIL import Image

        tlang = _TESSERACT_LANG.get(lang, "eng")
        image = Image.open(io.BytesIO(png))
        try:
            return str(pytesseract.image_to_string(image, lang=tlang))
        except Exception as exc:  # noqa: BLE001
            raise OcrError(f"Tesseract: {exc}") from exc


class CloudEngine:
    """Placeholder for a future cloud OCR provider (kept unavailable for now)."""

    name = "cloud"

    def is_available(self) -> bool:
        return False

    def recognize(self, png: bytes, *, lang: str) -> str:
        raise OcrError("Облачный OCR пока не настроен.")
