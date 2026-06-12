"""The desktop shell's in-process backend thread serves the app."""

from __future__ import annotations

import httpx

from hnt.desktop import ServerThread, free_port, wait_until_ready


def test_server_thread_serves_health() -> None:
    port = free_port()
    server = ServerThread(port)
    server.start()
    base = f"http://127.0.0.1:{port}"
    try:
        assert wait_until_ready(base, timeout=20.0)
        resp = httpx.get(f"{base}/api/health", timeout=2.0)
        assert resp.json()["name"] == "HyperNovelTranslator"
    finally:
        server.stop()
        server.join(timeout=5.0)
