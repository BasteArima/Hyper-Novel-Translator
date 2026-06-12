"""Smoke test: the package imports and exposes a version."""

from __future__ import annotations

import hnt


def test_version_present() -> None:
    assert isinstance(hnt.__version__, str)
    assert hnt.__version__
