"""FastAPI application factory."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from hnt import __version__
from hnt.config import Settings, get_settings
from hnt.db.migrate import migrate_app_db
from hnt.logging import configure_logging, get_logger
from hnt.paths import app_data_dir, frontend_dist_dir


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = app.state.settings
    configure_logging(debug=settings.debug, level=settings.log_level)
    log = get_logger("hnt.api")
    migrate_app_db()
    from hnt.settings.prices import reload_runtime

    reload_runtime()  # apply user price overrides to the in-memory pricing table
    log.info("api.startup", version=__version__, app_data_dir=str(app_data_dir()))
    yield
    log.info("api.shutdown")


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build and configure the FastAPI application."""
    settings = settings or get_settings()

    app = FastAPI(
        title="HyperNovelTranslator API",
        version=__version__,
        lifespan=lifespan,
    )
    app.state.settings = settings

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    from hnt.api.routes import (
        characters,
        comments,
        comparison,
        content,
        entities,
        glossary,
        health,
        ocr,
        projects,
        providers,
        qa,
        search,
        style,
        translation,
        update,
    )
    from hnt.api.routes import (
        settings as settings_routes,
    )

    app.include_router(health.router, prefix="/api")
    app.include_router(projects.router, prefix="/api")
    app.include_router(providers.router, prefix="/api")
    app.include_router(translation.router, prefix="/api")
    app.include_router(content.router, prefix="/api")
    app.include_router(settings_routes.router, prefix="/api")
    app.include_router(glossary.router, prefix="/api")
    app.include_router(entities.router, prefix="/api")
    app.include_router(characters.router, prefix="/api")
    app.include_router(style.router, prefix="/api")
    app.include_router(qa.router, prefix="/api")
    app.include_router(comparison.router, prefix="/api")
    app.include_router(ocr.router, prefix="/api")
    app.include_router(comments.router, prefix="/api")
    app.include_router(search.router, prefix="/api")
    app.include_router(update.router, prefix="/api")

    # Serve the built frontend (prod / packaged). Mounted last so /api/* wins.
    # html=True makes "/" return index.html. In dev the Vite server is used instead.
    dist = frontend_dist_dir()
    if dist is not None:
        app.mount("/", StaticFiles(directory=str(dist), html=True), name="frontend")

    return app
