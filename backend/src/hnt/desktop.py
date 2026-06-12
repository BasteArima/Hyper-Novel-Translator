"""Desktop shell (PyWebview).

Launches the FastAPI backend in a background thread on a free port — the backend
serves both the API and the built frontend, so the window has a single origin —
then opens a native WebView2 window pointing at it. Native file dialogs are exposed
to the UI through ``window.pywebview.api`` (see ``hnt/api/native.ts``).

Dev override: set ``HNT_DESKTOP_URL`` (e.g. http://localhost:5173) to point the
window at a running Vite dev server instead of the in-process build.
"""

from __future__ import annotations

import os
import socket
import sys
import threading
import time
from pathlib import Path

import httpx
import uvicorn
import webview

from hnt.api.app import create_app
from hnt.config import get_settings
from hnt.logging import configure_logging, get_logger

_HOST = "127.0.0.1"


def _configure_frozen_env() -> None:
    """When running as a PyInstaller bundle, point at the bundled frontend.

    Migrations resolve automatically (they sit next to ``hnt/db`` in the bundle);
    only the frontend dist needs an env hint, consumed by ``frontend_dist_dir``.
    """
    if getattr(sys, "frozen", False):
        meipass = Path(getattr(sys, "_MEIPASS", "."))
        os.environ.setdefault("HNT_FRONTEND_DIST", str(meipass / "frontend_dist"))


def free_port() -> int:
    """Pick an available TCP port on the loopback interface."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((_HOST, 0))
        return int(sock.getsockname()[1])


class ServerThread(threading.Thread):
    """Runs the uvicorn server in a daemon thread."""

    def __init__(self, port: int) -> None:
        super().__init__(daemon=True)
        config = uvicorn.Config(create_app(), host=_HOST, port=port, log_config=None)
        self._server = uvicorn.Server(config)

    def run(self) -> None:
        self._server.run()

    def stop(self) -> None:
        self._server.should_exit = True


def wait_until_ready(base_url: str, timeout: float = 20.0) -> bool:
    """Poll ``/api/health`` until the server responds or the timeout elapses."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            resp = httpx.get(f"{base_url}/api/health", timeout=1.0)
            if resp.status_code == 200:
                return True
        except httpx.HTTPError:
            pass
        time.sleep(0.15)
    return False


class NativeApi:
    """Methods exposed to the UI as ``window.pywebview.api.*``."""

    def __init__(self) -> None:
        self._window: webview.Window | None = None

    def _attach(self, window: webview.Window) -> None:
        self._window = window

    def pick_save_file(self, default_name: str = "book.hnt") -> str | None:
        assert self._window is not None
        result = self._window.create_file_dialog(
            webview.SAVE_DIALOG,
            save_filename=default_name,
            file_types=("HNT project (*.hnt)", "All files (*.*)"),
        )
        if isinstance(result, list | tuple):
            return str(result[0]) if result else None
        return str(result) if result else None

    def pick_open_file(self) -> str | None:
        assert self._window is not None
        result = self._window.create_file_dialog(
            webview.OPEN_DIALOG,
            file_types=("HNT project (*.hnt)", "All files (*.*)"),
        )
        if isinstance(result, list | tuple):
            return str(result[0]) if result else None
        return str(result) if result else None

    def pick_import_file(self) -> str | None:
        assert self._window is not None
        result = self._window.create_file_dialog(
            webview.OPEN_DIALOG,
            file_types=(
                "Книги и документы "
                "(*.txt;*.md;*.docx;*.rtf;*.pdf;*.html;*.htm;*.xhtml;*.epub;*.fb2)",
                "All files (*.*)",
            ),
        )
        if isinstance(result, list | tuple):
            return str(result[0]) if result else None
        return str(result) if result else None

    def pick_import_files(self) -> list[str]:
        assert self._window is not None
        result = self._window.create_file_dialog(
            webview.OPEN_DIALOG,
            allow_multiple=True,
            file_types=(
                "Книги и документы "
                "(*.txt;*.md;*.docx;*.rtf;*.pdf;*.html;*.htm;*.xhtml;*.epub;*.fb2)",
                "All files (*.*)",
            ),
        )
        if isinstance(result, list | tuple):
            return [str(p) for p in result]
        return [str(result)] if result else []

    def pick_folder(self) -> str | None:
        assert self._window is not None
        result = self._window.create_file_dialog(webview.FOLDER_DIALOG)
        if isinstance(result, list | tuple):
            return str(result[0]) if result else None
        return str(result) if result else None

    def pick_export_file(self, default_name: str = "translation.docx") -> str | None:
        assert self._window is not None
        result = self._window.create_file_dialog(
            webview.SAVE_DIALOG,
            save_filename=default_name,
            file_types=(
                "Word (*.docx)",
                "EPUB (*.epub)",
                "PDF (*.pdf)",
                "HTML (*.html)",
                "Markdown (*.md)",
                "RTF (*.rtf)",
                "Text (*.txt)",
                "All files (*.*)",
            ),
        )
        if isinstance(result, list | tuple):
            return str(result[0]) if result else None
        return str(result) if result else None


def main() -> None:
    _configure_frozen_env()
    settings = get_settings()
    configure_logging(debug=settings.debug, level=settings.log_level)
    log = get_logger("hnt.desktop")

    dev_url = os.environ.get("HNT_DESKTOP_URL")
    if dev_url:
        url = dev_url
        log.info("desktop.dev_url", url=url)
    else:
        port = free_port()
        ServerThread(port).start()
        url = f"http://{_HOST}:{port}"
        if not wait_until_ready(url):
            log.error("desktop.backend_not_ready", url=url)
            raise RuntimeError("Backend failed to start")
        log.info("desktop.backend_ready", url=url)

    api = NativeApi()
    window = webview.create_window(
        "HyperNovelTranslator",
        url=url,
        js_api=api,
        width=1280,
        height=820,
        min_size=(900, 600),
    )
    assert window is not None
    api._attach(window)
    webview.start()

    # The window has closed. Hard-exit so nothing lingers — the uvicorn server
    # thread and any native WebView2 threads are terminated immediately, and the
    # launching console (start.bat) returns and closes.
    log.info("desktop.window_closed")
    os._exit(0)


if __name__ == "__main__":
    main()
