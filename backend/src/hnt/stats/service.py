"""Compute book-level usage/cost stats and a completion-cost forecast."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import func
from sqlalchemy.orm import Session, sessionmaker

from hnt.db.project_models import Segment, Translation


@dataclass(frozen=True)
class BookStats:
    segments_total: int
    segments_translated: int
    prompt_tokens: int
    completion_tokens: int
    cost: float
    projected_total_cost: float


def book_stats(maker: sessionmaker[Session]) -> BookStats:
    with maker() as session:
        total = session.query(func.count(Segment.id)).scalar() or 0
        translated, ptok, ctok, cost = (
            session.query(
                func.count(Translation.id),
                func.coalesce(func.sum(Translation.prompt_tokens), 0),
                func.coalesce(func.sum(Translation.completion_tokens), 0),
                func.coalesce(func.sum(Translation.cost), 0.0),
            )
            .filter(Translation.is_current.is_(True), Translation.content != "")
            .one()
        )

        cost = float(cost)
        # Forecast remaining cost by extrapolating the average cost per segment.
        projected = cost + (cost / translated) * (total - translated) if translated else cost
        return BookStats(
            segments_total=int(total),
            segments_translated=int(translated),
            prompt_tokens=int(ptok),
            completion_tokens=int(ctok),
            cost=cost,
            projected_total_cost=float(projected),
        )
