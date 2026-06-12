"""Application configuration.

Settings are read from environment variables (prefix ``HNT_``) and an optional
``.env`` file, falling back to sensible local-first defaults.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="HNT_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Server ---
    host: str = "127.0.0.1"
    # Default dev port for the standalone API runner. The desktop shell (task 0.5)
    # picks a free port at launch instead.
    port: int = 8756

    # --- Behaviour ---
    debug: bool = False
    log_level: str = "INFO"

    # Origins allowed to call the API (the Vite dev server during development).
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]


@lru_cache
def get_settings() -> Settings:
    """Return the cached application settings."""
    return Settings()
