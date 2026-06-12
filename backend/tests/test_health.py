"""API smoke test: the health endpoint responds."""

from __future__ import annotations

from fastapi.testclient import TestClient

from hnt.api.app import create_app


def test_health_ok() -> None:
    with TestClient(create_app()) as client:
        resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["name"] == "HyperNovelTranslator"
    assert body["version"]
