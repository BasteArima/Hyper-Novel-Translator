"""Background manager for entity-extraction jobs with SSE progress."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from functools import cache

from sqlalchemy.orm import Session, sessionmaker

from hnt.db.project_models import Project
from hnt.knowledge.extraction import extract_entities
from hnt.logging import get_logger
from hnt.projects.manager import get_project_manager
from hnt.providers.llm.base import TranslationProvider
from hnt.providers.llm.factory import build_provider
from hnt.providers.service import get_provider_secret

log = get_logger("hnt.extraction")

_TERMINAL = {"completed", "failed", "cancelled"}


class JobNotFoundError(Exception):
    """No extraction job with the given id."""


@dataclass
class ExtractionUpdate:
    status: str
    done: int
    total: int
    written: int
    error: str | None = None


@dataclass
class _Job:
    job_id: int
    latest: ExtractionUpdate
    cancelled: bool = False
    finished: asyncio.Event = field(default_factory=asyncio.Event)
    subscribers: set[asyncio.Queue[ExtractionUpdate]] = field(default_factory=set)


class ExtractionManager:
    def __init__(self) -> None:
        self._jobs: dict[int, _Job] = {}
        self._next = 1

    async def start(self, *, provider_id: int, model: str, max_candidates: int = 150) -> int:
        project = get_project_manager().require_current()
        info, secret = get_provider_secret(provider_id)
        provider = build_provider(info.provider_type, api_key=secret, base_url=info.base_url)
        with project.sessionmaker() as session:
            row = session.query(Project).first()
            target_lang = row.target_lang if row else "ru"

        job_id = self._next
        self._next += 1
        job = _Job(job_id, ExtractionUpdate("queued", 0, 0, 0))
        self._jobs[job_id] = job
        asyncio.create_task(
            self._run(job, provider, project.sessionmaker, model, target_lang, max_candidates)
        )
        return job_id

    async def _run(
        self,
        job: _Job,
        provider: TranslationProvider,
        maker: sessionmaker[Session],
        model: str,
        target_lang: str,
        max_candidates: int,
    ) -> None:
        def emit(update: ExtractionUpdate) -> None:
            job.latest = update
            for queue in list(job.subscribers):
                queue.put_nowait(update)

        def on_progress(done: int, total: int) -> None:
            emit(ExtractionUpdate("running", done, total, job.latest.written))

        try:
            written = await extract_entities(
                maker=maker,
                provider=provider,
                model=model,
                target_lang=target_lang,
                max_candidates=max_candidates,
                on_progress=on_progress,
                is_cancelled=lambda: job.cancelled,
            )
            status = "cancelled" if job.cancelled else "completed"
            emit(ExtractionUpdate(status, job.latest.total, job.latest.total, written))
        except Exception as exc:  # noqa: BLE001 — surface to client
            log.exception("extraction.failed", job_id=job.job_id)
            emit(ExtractionUpdate("failed", job.latest.done, job.latest.total, 0, error=str(exc)))
        finally:
            job.finished.set()

    def cancel(self, job_id: int) -> bool:
        job = self._jobs.get(job_id)
        if job is None or job.finished.is_set():
            return False
        job.cancelled = True
        return True

    def status(self, job_id: int) -> ExtractionUpdate:
        job = self._jobs.get(job_id)
        if job is None:
            raise JobNotFoundError(str(job_id))
        return job.latest

    async def events(self, job_id: int) -> AsyncIterator[ExtractionUpdate]:
        job = self._jobs.get(job_id)
        if job is None:
            raise JobNotFoundError(str(job_id))
        queue: asyncio.Queue[ExtractionUpdate] = asyncio.Queue()
        job.subscribers.add(queue)
        try:
            yield job.latest
            if job.latest.status in _TERMINAL:
                return
            while True:
                update = await queue.get()
                yield update
                if update.status in _TERMINAL:
                    return
        finally:
            job.subscribers.discard(queue)

    async def wait(self, job_id: int) -> ExtractionUpdate:
        job = self._jobs.get(job_id)
        if job is None:
            raise JobNotFoundError(str(job_id))
        await job.finished.wait()
        return job.latest


@cache
def get_extraction_manager() -> ExtractionManager:
    return ExtractionManager()
