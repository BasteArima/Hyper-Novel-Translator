"""The backend serves the built frontend at '/' while keeping /api working."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from hnt.api.app import create_app
from hnt.paths import frontend_dist_dir


@pytest.mark.skipif(frontend_dist_dir() is None, reason="frontend not built")
def test_serves_index_and_api() -> None:
    with TestClient(create_app()) as client:
        index = client.get("/")
        assert index.status_code == 200
        assert "HyperNovelTranslator" in index.text

        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"
