"""Standalone entry point to run the API server (``hnt-api``).

Used for development. The packaged desktop app launches the server in-process via
``hnt.desktop`` (task 0.5) so it can pick a free port and coordinate the window.
"""

from __future__ import annotations

import uvicorn

from hnt.config import get_settings
from hnt.logging import configure_logging


def main() -> None:
    settings = get_settings()
    configure_logging(debug=settings.debug, level=settings.log_level)
    uvicorn.run(
        "hnt.api.app:create_app",
        factory=True,
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
        log_config=None,
    )


if __name__ == "__main__":
    main()
