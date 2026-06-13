"""Project-database models (one DB per ``.hnt`` book file).

The core schema for Stage 1: book structure (chapters/segments), translations with
versions and token/cost accounting, translation memory (approved decisions), and
translation runs (batch jobs). The knowledge base, glossary, and character cards
arrive in Stage 2+.

Bump ``PROJECT_SCHEMA_VERSION`` whenever these models change and add a migration
step in ``hnt.db.project_migrate``; the version is written to ``PRAGMA user_version``.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from hnt.db.base import ProjectBase, TimestampMixin

PROJECT_SCHEMA_VERSION = 7


class SegmentKind(StrEnum):
    HEADING = "heading"
    PARAGRAPH = "paragraph"
    DIALOGUE = "dialogue"


class SegmentStatus(StrEnum):
    UNTRANSLATED = "untranslated"
    TRANSLATING = "translating"
    TRANSLATED = "translated"
    EDITED = "edited"
    APPROVED = "approved"


class TranslationMode(StrEnum):
    LITERAL = "literal"
    LITERARY = "literary"
    PUBLISHING = "publishing"
    AUTHOR = "author"
    CUSTOM = "custom"


class RunScope(StrEnum):
    BOOK = "book"
    CHAPTER = "chapter"
    SEGMENT = "segment"


class RunStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TMKind(StrEnum):
    NAME = "name"
    PLACE = "place"
    ORG = "org"
    TERM = "term"
    PHRASE = "phrase"


class EntityType(StrEnum):
    CHARACTER = "character"
    PLACE = "place"
    ORG = "org"
    TERM = "term"
    ITEM = "item"
    MAGIC = "magic"
    EVENT = "event"
    WORLD = "world"


class QAReportKind(StrEnum):
    AI = "ai"
    CONSISTENCY = "consistency"


class QAIssueStatus(StrEnum):
    OPEN = "open"
    FIXED = "fixed"
    IGNORED = "ignored"


class Project(ProjectBase, TimestampMixin):
    """Top-level book metadata. A project file holds exactly one project row."""

    __tablename__ = "project"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(500))
    author: Mapped[str | None] = mapped_column(String(300), default=None)
    description: Mapped[str | None] = mapped_column(Text, default=None)
    source_lang: Mapped[str] = mapped_column(String(20))
    target_lang: Mapped[str] = mapped_column(String(20))

    translation_mode: Mapped[str] = mapped_column(
        String(20), default=TranslationMode.LITERARY.value
    )
    # Style sliders (literariness, adaptation, emotion, humor, metaphors, slang...).
    style_params: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    # Auto-detected author/style profile (filled in Stage 3).
    style_profile: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)

    # Default provider for translation (id references the app DB; no cross-DB FK).
    default_provider_id: Mapped[int | None] = mapped_column(Integer, default=None)
    default_model: Mapped[str | None] = mapped_column(String(200), default=None)

    chapters: Mapped[list[Chapter]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="Chapter.position",
    )


class Chapter(ProjectBase, TimestampMixin):
    """A chapter within the book."""

    __tablename__ = "chapter"
    __table_args__ = (UniqueConstraint("project_id", "position"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("project.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int] = mapped_column(Integer)
    title: Mapped[str | None] = mapped_column(String(500), default=None)
    # Rolling summary of this chapter, used as context for later chapters.
    summary: Mapped[str | None] = mapped_column(Text, default=None)

    project: Mapped[Project] = relationship(back_populates="chapters")
    segments: Mapped[list[Segment]] = relationship(
        back_populates="chapter",
        cascade="all, delete-orphan",
        order_by="Segment.position",
    )


class Segment(ProjectBase, TimestampMixin):
    """An atomic unit of source text (paragraph / dialogue line / heading)."""

    __tablename__ = "segment"
    __table_args__ = (UniqueConstraint("chapter_id", "position"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    chapter_id: Mapped[int] = mapped_column(
        ForeignKey("chapter.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(30), default=SegmentKind.PARAGRAPH.value)
    source_text: Mapped[str] = mapped_column(Text)
    source_hash: Mapped[str] = mapped_column(String(64), default="", index=True)
    char_count: Mapped[int] = mapped_column(Integer, default=0)
    source_tokens: Mapped[int | None] = mapped_column(Integer, default=None)
    status: Mapped[str] = mapped_column(
        String(20), default=SegmentStatus.UNTRANSLATED.value, index=True
    )

    chapter: Mapped[Chapter] = relationship(back_populates="segments")
    translations: Mapped[list[Translation]] = relationship(
        back_populates="segment",
        cascade="all, delete-orphan",
        order_by="Translation.id",
    )


class Translation(ProjectBase, TimestampMixin):
    """A translation of a segment. Multiple may exist (model comparison); the one
    with ``is_current`` is shown in the editor."""

    __tablename__ = "translation"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    segment_id: Mapped[int] = mapped_column(
        ForeignKey("segment.id", ondelete="CASCADE"), index=True
    )
    content: Mapped[str] = mapped_column(Text, default="")
    provider: Mapped[str | None] = mapped_column(String(50), default=None)
    model: Mapped[str | None] = mapped_column(String(200), default=None)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True)

    prompt_tokens: Mapped[int | None] = mapped_column(Integer, default=None)
    completion_tokens: Mapped[int | None] = mapped_column(Integer, default=None)
    cost: Mapped[float] = mapped_column(Float, default=0.0)
    run_id: Mapped[int | None] = mapped_column(
        ForeignKey("translation_run.id", ondelete="SET NULL"), default=None, index=True
    )

    segment: Mapped[Segment] = relationship(back_populates="translations")
    versions: Mapped[list[Version]] = relationship(
        back_populates="translation",
        cascade="all, delete-orphan",
        order_by="Version.version_no",
    )


class Version(ProjectBase, TimestampMixin):
    """A historical snapshot of a translation, for diff/rollback."""

    __tablename__ = "version"
    __table_args__ = (UniqueConstraint("translation_id", "version_no"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    translation_id: Mapped[int] = mapped_column(
        ForeignKey("translation.id", ondelete="CASCADE"), index=True
    )
    version_no: Mapped[int] = mapped_column(Integer)
    content: Mapped[str] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(String(500), default=None)

    translation: Mapped[Translation] = relationship(back_populates="versions")


class TranslationMemory(ProjectBase, TimestampMixin):
    """Approved translation decisions (names, terms, phrases) reused book-wide."""

    __tablename__ = "translation_memory"
    __table_args__ = (UniqueConstraint("source", "kind"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source: Mapped[str] = mapped_column(String(500), index=True)
    target: Mapped[str] = mapped_column(String(500))
    kind: Mapped[str] = mapped_column(String(30), default=TMKind.TERM.value)
    note: Mapped[str | None] = mapped_column(String(500), default=None)


class TranslationRun(ProjectBase, TimestampMixin):
    """A batch translation job over the book, a chapter, or a single segment."""

    __tablename__ = "translation_run"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    scope: Mapped[str] = mapped_column(String(20))
    # chapter_id or segment_id depending on scope; null for whole-book runs.
    target_id: Mapped[int | None] = mapped_column(Integer, default=None)
    provider: Mapped[str | None] = mapped_column(String(50), default=None)
    model: Mapped[str | None] = mapped_column(String(200), default=None)
    status: Mapped[str] = mapped_column(String(20), default=RunStatus.QUEUED.value)

    segments_total: Mapped[int] = mapped_column(Integer, default=0)
    segments_done: Mapped[int] = mapped_column(Integer, default=0)
    prompt_tokens: Mapped[int] = mapped_column(Integer, default=0)
    completion_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cost: Mapped[float] = mapped_column(Float, default=0.0)
    error: Mapped[str | None] = mapped_column(Text, default=None)


class KnowledgeEntity(ProjectBase, TimestampMixin):
    """A knowledge-base entity: character, place, term, etc. (Stage 2)."""

    __tablename__ = "knowledge_entity"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    entity_type: Mapped[str] = mapped_column(String(30), default=EntityType.TERM.value, index=True)
    name: Mapped[str] = mapped_column(String(500), index=True)
    aliases: Mapped[list[str]] = mapped_column(JSON, default=list)
    description: Mapped[str | None] = mapped_column(Text, default=None)
    # Translation proposed by extraction; user edits/approves it (task 2.4).
    proposed_target: Mapped[str] = mapped_column(String(500), default="")
    # Occurrence count from extraction; helps rank what to review first.
    frequency: Mapped[int] = mapped_column(Integer, default=0)
    approved: Mapped[bool] = mapped_column(Boolean, default=False)


class GlossaryEntry(ProjectBase, TimestampMixin):
    """A curated term→translation mapping, applied book-wide.

    ``keep_original`` marks "do not translate" entries (names/brands kept as-is).
    Read by the Context Builder with priority over TranslationMemory.
    """

    __tablename__ = "glossary_entry"
    __table_args__ = (UniqueConstraint("source", "category"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source: Mapped[str] = mapped_column(String(500), index=True)
    target: Mapped[str] = mapped_column(String(500), default="")
    keep_original: Mapped[bool] = mapped_column(Boolean, default=False)
    category: Mapped[str] = mapped_column(String(50), default=EntityType.TERM.value)
    note: Mapped[str | None] = mapped_column(String(500), default=None)


class CharacterCard(ProjectBase, TimestampMixin):
    """A character profile used to keep each character's voice consistent (Stage 3)."""

    __tablename__ = "character_card"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(300), index=True)
    aliases: Mapped[list[str]] = mapped_column(JSON, default=list)
    gender: Mapped[str | None] = mapped_column(String(30), default=None)
    age: Mapped[str | None] = mapped_column(String(50), default=None)
    speech: Mapped[str | None] = mapped_column(Text, default=None)
    personality: Mapped[str | None] = mapped_column(Text, default=None)
    notes: Mapped[str | None] = mapped_column(Text, default=None)


class QAReport(ProjectBase, TimestampMixin):
    """A saved quality-assurance report (AI review or consistency scan) — Stage 4.3."""

    __tablename__ = "qa_report"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(20), default=QAReportKind.AI.value, index=True)
    scope: Mapped[str] = mapped_column(String(20), default=RunScope.BOOK.value)
    target_id: Mapped[int | None] = mapped_column(Integer, default=None)
    provider: Mapped[str | None] = mapped_column(String(50), default=None)
    model: Mapped[str | None] = mapped_column(String(200), default=None)
    issues_total: Mapped[int] = mapped_column(Integer, default=0)

    issues: Mapped[list[QAIssue]] = relationship(
        back_populates="report",
        cascade="all, delete-orphan",
        order_by="QAIssue.id",
    )


class QAIssue(ProjectBase, TimestampMixin):
    """A single finding within a :class:`QAReport`."""

    __tablename__ = "qa_issue"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    report_id: Mapped[int] = mapped_column(
        ForeignKey("qa_report.id", ondelete="CASCADE"), index=True
    )
    # Segment is referenced loosely: it may be deleted/re-imported after the report.
    segment_id: Mapped[int | None] = mapped_column(Integer, default=None)
    chapter_id: Mapped[int | None] = mapped_column(Integer, default=None)
    segment_position: Mapped[int | None] = mapped_column(Integer, default=None)
    chapter_title: Mapped[str | None] = mapped_column(String(500), default=None)
    severity: Mapped[str] = mapped_column(String(20), default="medium")
    category: Mapped[str] = mapped_column(String(100), default="general")
    message: Mapped[str] = mapped_column(Text, default="")
    source_excerpt: Mapped[str] = mapped_column(Text, default="")
    target_excerpt: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default=QAIssueStatus.OPEN.value, index=True)

    report: Mapped[QAReport] = relationship(back_populates="issues")


class Comment(ProjectBase, TimestampMixin):
    """A translator's note attached to a segment (Stage 6.3)."""

    __tablename__ = "comment"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    segment_id: Mapped[int] = mapped_column(
        ForeignKey("segment.id", ondelete="CASCADE"), index=True
    )
    body: Mapped[str] = mapped_column(Text, default="")
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)
