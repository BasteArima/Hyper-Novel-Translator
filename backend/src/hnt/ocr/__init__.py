"""Optical character recognition for scanned PDFs / images (Stage 5.6).

Engines sit behind a small interface (:class:`OcrEngine`) and are selected by name.
The default is RapidOCR (bundled ONNX models, no external install, Apache-2.0); Tesseract
is picked up if installed; a cloud engine slot exists for a future provider. All engine
dependencies are optional — an unavailable engine reports ``is_available() == False``
instead of raising at import time.
"""
