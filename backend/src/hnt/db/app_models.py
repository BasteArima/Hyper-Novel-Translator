"""App-database models: global settings, provider configs, recent projects.

API keys are **never** stored here — only a ``key_ref`` pointing at the OS keyring
entry (task 0.7). This DB is safe to back up without leaking secrets.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import JSON, Boolean, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from hnt.db.base import AppBase, TimestampMixin


class ProviderConfig(AppBase, TimestampMixin):
    """A configured model provider (OpenAI, Claude, Ollama, ...)."""

    __tablename__ = "provider_config"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Adapter type: "openai" | "claude" | "gemini" | "deepseek" | "mistral"
    # | "openrouter" | "ollama".
    provider_type: Mapped[str] = mapped_column(String(50))
    # User-facing label, unique so users can have several of the same type.
    name: Mapped[str] = mapped_column(String(120), unique=True)
    base_url: Mapped[str | None] = mapped_column(String(500), default=None)
    default_model: Mapped[str | None] = mapped_column(String(200), default=None)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    # Keyring account identifier for the API key (None for local providers).
    key_ref: Mapped[str | None] = mapped_column(String(200), default=None)
    # Adapter-specific extra options.
    extra: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class Setting(AppBase, TimestampMixin):
    """Global key/value application setting."""

    __tablename__ = "setting"

    key: Mapped[str] = mapped_column(String(120), primary_key=True)
    value: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class RecentProject(AppBase, TimestampMixin):
    """Most-recently-opened project files, for the start screen."""

    __tablename__ = "recent_project"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    path: Mapped[str] = mapped_column(Text, unique=True)
    title: Mapped[str | None] = mapped_column(String(300), default=None)
