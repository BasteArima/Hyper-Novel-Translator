"""Analyze a book's writing style via the LLM and store it in style_profile."""

from __future__ import annotations

from sqlalchemy.orm import Session, sessionmaker

from hnt.db.project_models import Project, Segment
from hnt.providers.llm.base import TranslationProvider
from hnt.translation.prompts import language_name

_SAMPLE_CHARS = 8000

_SYSTEM = (
    "You are a literary analyst. Analyze the writing style of the book excerpt below. "
    "In 3-5 sentences, describe the genre, the narration (person and tense), the level of "
    "formality, and the overall tone. This will guide a translator in keeping a consistent "
    "style across the whole book. Write the analysis in {language}. Output only the analysis."
)


def _sample(session: Session) -> str:
    rows = (
        session.query(Segment.source_text)
        .order_by(Segment.chapter_id, Segment.position)
        .limit(300)
        .all()
    )
    return "\n".join(r[0] for r in rows)[:_SAMPLE_CHARS]


async def analyze_style(
    *,
    maker: sessionmaker[Session],
    provider: TranslationProvider,
    model: str,
    max_tokens: int = 600,
) -> dict[str, str]:
    """Run one LLM analysis pass and persist the result to Project.style_profile."""
    with maker() as session:
        project = session.query(Project).first()
        if project is None:
            raise ValueError("Project has no project row")
        target_lang = project.target_lang
        sample = _sample(session)
    if not sample.strip():
        return {}

    result = await provider.complete(
        system=_SYSTEM.format(language=language_name(target_lang)),
        user=sample,
        model=model,
        max_tokens=max_tokens,
    )
    profile = {"summary": result.text.strip()}
    with maker.begin() as session:
        project = session.query(Project).first()
        if project is not None:
            project.style_profile = profile
    return profile
