"""Background manager for OCR import jobs with SSE progress (Stage 5.6)."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

from sqlalchemy.orm import Session, sessionmaker

from hnt.db.project_models import Project
from hnt.importing.service import import_book
from hnt.logging import get_logger
from hnt.ocr.base import OcrEngine
from hnt.ocr.service import get_engine, ocr_document
from hnt.projects.manager import get_project_manager

log = get_logger("hnt.ocr")

_TERMINAL = {"completed", "failed", "cancelled"}


class JobNotFoundError(Exception):
    """No OCR job with the given id."""


@dataclass
class OcrUpdate:
    status: str
    done: int
    total: int
    chapters: int = 0
    segments: int = 0
    error: str | None = None


@dataclass
class _Job:
    job_id: int
    latest: OcrUpdate
    cancelled: bool = False
    finished: asyncio.Event = field(default_factory=asyncio.Event)
    subscribers: set[asyncio.Queue[OcrUpdate]] = field(default_factory=set)


class OcrManager:
    def __init__(self) -> None:
        self._jobs: dict[int, _Job] = {}
        self._next = 1

    async def start(self, *, path: str, engine_name: str | None) -> int:
        project = get_project_manager().require_current()
        engine = get_engine(engine_name)  # raises OcrError if unavailable
        with project.sessionmaker() as session:
            row = session.query(Project).first()
            lang = row.source_lang if row else "en"

        job_id = self._next
        self._next += 1
        job = _Job(job_id, OcrUpdate("queued", 0, 0))
        self._jobs[job_id] = job
        asyncio.create_task(self._run(job, project.sessionmaker, Path(path), engine, lang))
        return job_id

    async def _run(
        self,
        job: _Job,
        maker: sessionmaker[Session],
        path: Path,
        engine: OcrEngine,
        lang: str,
    ) -> None:
        def emit(update: OcrUpdate) -> None:
            job.latest = update
            for queue in list(job.subscribers):
                queue.put_nowait(update)

        def on_progress(done: int, total: int) -> None:
            emit(OcrUpdate("running", done, total))

        try:
            # OCR is CPU-bound; run it off the event loop so SSE/cancel stay responsive.
            book = await asyncio.to_thread(
                ocr_document,
                path,
                engine=engine,
                lang=lang,
                on_progress=on_progress,
                is_cancelled=lambda: job.cancelled,
            )
            if job.cancelled:
                emit(OcrUpdate("cancelled", job.latest.done, job.latest.total))
                return
            chapters, segments = import_book(book, maker)
            emit(OcrUpdate("completed", job.latest.total, job.latest.total, chapters, segments))
        except Exception as exc:  # noqa: BLE001 — surface to client
            log.exception("ocr.failed", job_id=job.job_id)
            emit(OcrUpdate("failed", job.latest.done, job.latest.total, error=str(exc)))
        finally:
            job.finished.set()

    def cancel(self, job_id: int) -> bool:
        job = self._jobs.get(job_id)
        if job is None or job.finished.is_set():
            return False
        job.cancelled = True
        return True

    def status(self, job_id: int) -> OcrUpdate:
        job = self._jobs.get(job_id)
        if job is None:
            raise JobNotFoundError(str(job_id))
        return job.latest

    async def events(self, job_id: int) -> AsyncIterator[OcrUpdate]:
        job = self._jobs.get(job_id)
        if job is None:
            raise JobNotFoundError(str(job_id))
        queue: asyncio.Queue[OcrUpdate] = asyncio.Queue()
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

    async def wait(self, job_id: int) -> OcrUpdate:
        job = self._jobs.get(job_id)
        if job is None:
            raise JobNotFoundError(str(job_id))
        await job.finished.wait()
        return job.latest


@cache
def get_ocr_manager() -> OcrManager:
    return OcrManager()
