"""Background manager for AI-QA review jobs with SSE progress (Stage 4.2)."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from functools import cache

from sqlalchemy.orm import Session, sessionmaker

from hnt.db.project_models import Project
from hnt.logging import get_logger
from hnt.projects.manager import get_project_manager
from hnt.providers.llm.base import TranslationProvider
from hnt.providers.llm.factory import build_provider
from hnt.providers.service import get_provider_secret
from hnt.qa import reports
from hnt.qa.ai_review import AiQaIssue, review_translations

log = get_logger("hnt.ai_qa")

_TERMINAL = {"completed", "failed", "cancelled"}


class JobNotFoundError(Exception):
    """No AI-QA job with the given id."""


@dataclass
class AiQaUpdate:
    status: str
    done: int
    total: int
    issues_found: int
    report_id: int | None = None
    error: str | None = None


@dataclass
class _Job:
    job_id: int
    latest: AiQaUpdate
    issues: list[AiQaIssue] = field(default_factory=list)
    cancelled: bool = False
    finished: asyncio.Event = field(default_factory=asyncio.Event)
    subscribers: set[asyncio.Queue[AiQaUpdate]] = field(default_factory=set)


class AiQaManager:
    def __init__(self) -> None:
        self._jobs: dict[int, _Job] = {}
        self._next = 1

    async def start(
        self, *, provider_id: int, model: str, scope: str, target_id: int | None
    ) -> int:
        project = get_project_manager().require_current()
        info, secret = get_provider_secret(provider_id)
        provider = build_provider(info.provider_type, api_key=secret, base_url=info.base_url)
        provider_label = str(info.provider_type)
        with project.sessionmaker() as session:
            row = session.query(Project).first()
            source_lang = row.source_lang if row else "en"
            target_lang = row.target_lang if row else "ru"

        job_id = self._next
        self._next += 1
        job = _Job(job_id, AiQaUpdate("queued", 0, 0, 0))
        self._jobs[job_id] = job
        asyncio.create_task(
            self._run(
                job,
                provider,
                project.sessionmaker,
                model,
                provider_label,
                source_lang,
                target_lang,
                scope,
                target_id,
            )
        )
        return job_id

    async def _run(
        self,
        job: _Job,
        provider: TranslationProvider,
        maker: sessionmaker[Session],
        model: str,
        provider_label: str,
        source_lang: str,
        target_lang: str,
        scope: str,
        target_id: int | None,
    ) -> None:
        def emit(update: AiQaUpdate) -> None:
            job.latest = update
            for queue in list(job.subscribers):
                queue.put_nowait(update)

        def on_progress(done: int, total: int, issues_found: int) -> None:
            emit(AiQaUpdate("running", done, total, issues_found))

        try:
            issues = await review_translations(
                maker=maker,
                provider=provider,
                model=model,
                source_lang=source_lang,
                target_lang=target_lang,
                scope=scope,
                target_id=target_id,
                on_progress=on_progress,
                is_cancelled=lambda: job.cancelled,
            )
            job.issues = issues
            # Persist the report (even if cancelled — partial results are still useful).
            report_id = reports.save_report(
                maker,
                kind="ai",
                scope=scope,
                target_id=target_id,
                provider=provider_label,
                model=model,
                issues=[reports.from_ai_issue(i) for i in issues],
            )
            status = "cancelled" if job.cancelled else "completed"
            emit(
                AiQaUpdate(
                    status, job.latest.total, job.latest.total, len(issues), report_id=report_id
                )
            )
        except Exception as exc:  # noqa: BLE001 — surface to client
            log.exception("ai_qa.failed", job_id=job.job_id)
            emit(AiQaUpdate("failed", job.latest.done, job.latest.total, 0, error=str(exc)))
        finally:
            job.finished.set()

    def cancel(self, job_id: int) -> bool:
        job = self._jobs.get(job_id)
        if job is None or job.finished.is_set():
            return False
        job.cancelled = True
        return True

    def status(self, job_id: int) -> AiQaUpdate:
        job = self._jobs.get(job_id)
        if job is None:
            raise JobNotFoundError(str(job_id))
        return job.latest

    def result(self, job_id: int) -> list[AiQaIssue]:
        job = self._jobs.get(job_id)
        if job is None:
            raise JobNotFoundError(str(job_id))
        return job.issues

    async def events(self, job_id: int) -> AsyncIterator[AiQaUpdate]:
        job = self._jobs.get(job_id)
        if job is None:
            raise JobNotFoundError(str(job_id))
        queue: asyncio.Queue[AiQaUpdate] = asyncio.Queue()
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

    async def wait(self, job_id: int) -> AiQaUpdate:
        job = self._jobs.get(job_id)
        if job is None:
            raise JobNotFoundError(str(job_id))
        await job.finished.wait()
        return job.latest


@cache
def get_ai_qa_manager() -> AiQaManager:
    return AiQaManager()
