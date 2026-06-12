"""Manage translation runs as background asyncio tasks with progress fan-out.

Each run executes on the server event loop; subscribers (SSE clients) receive
``RunUpdate`` events via per-subscriber queues. Cancellation is cooperative —
the executor checks the flag between batches.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from functools import cache

from sqlalchemy.orm import Session, sessionmaker

from hnt.db.project_models import RunStatus, TranslationRun
from hnt.logging import get_logger
from hnt.projects.manager import get_project_manager
from hnt.providers.llm.base import TranslationProvider
from hnt.providers.llm.factory import build_provider
from hnt.providers.llm.fallback import ChainProvider, ProviderTarget
from hnt.providers.service import get_provider_secret
from hnt.translation.runner import RunConfig, RunUpdate, execute_run

log = get_logger("hnt.translation")

_TERMINAL = {RunStatus.COMPLETED.value, RunStatus.CANCELLED.value, RunStatus.FAILED.value}


class RunNotFoundError(Exception):
    """No run with the given id is tracked."""


def _queued() -> RunUpdate:
    return RunUpdate(
        status=RunStatus.QUEUED.value,
        segments_total=0,
        segments_done=0,
        prompt_tokens=0,
        completion_tokens=0,
        cost=0.0,
    )


@dataclass
class _RunState:
    run_id: int
    maker: sessionmaker[Session]
    scope: str
    target_id: int | None
    latest: RunUpdate
    cancelled: bool = False
    finished: asyncio.Event = field(default_factory=asyncio.Event)
    subscribers: set[asyncio.Queue[RunUpdate]] = field(default_factory=set)


class RunManager:
    def __init__(self) -> None:
        self._runs: dict[int, _RunState] = {}

    async def start(
        self,
        *,
        scope: str,
        target_id: int | None,
        provider_id: int,
        model: str,
        fallback_provider_id: int | None = None,
        fallback_model: str | None = None,
    ) -> int:
        project = get_project_manager().require_current()
        info, secret = get_provider_secret(provider_id)
        primary = build_provider(info.provider_type, api_key=secret, base_url=info.base_url)

        provider: TranslationProvider = primary
        provider_name = info.name
        if fallback_provider_id is not None and fallback_provider_id != provider_id:
            b_info, b_secret = get_provider_secret(fallback_provider_id)
            backup = build_provider(
                b_info.provider_type, api_key=b_secret, base_url=b_info.base_url
            )
            provider = ChainProvider(
                [
                    ProviderTarget(primary, model=model, label=info.name),
                    ProviderTarget(backup, model=fallback_model or model, label=b_info.name),
                ]
            )
            provider_name = f"{info.name} → {b_info.name}"

        with project.sessionmaker.begin() as session:
            run = TranslationRun(
                scope=scope, target_id=target_id, provider=provider_name, model=model
            )
            session.add(run)
            session.flush()
            run_id = run.id

        state = _RunState(
            run_id=run_id,
            maker=project.sessionmaker,
            scope=scope,
            target_id=target_id,
            latest=_queued(),
        )
        self._runs[run_id] = state
        config = RunConfig(model=model, provider_name=provider_name)
        asyncio.create_task(self._execute(state, provider, scope, target_id, config))
        return run_id

    async def _execute(
        self,
        state: _RunState,
        provider: TranslationProvider,
        scope: str,
        target_id: int | None,
        config: RunConfig,
    ) -> None:
        def on_progress(update: RunUpdate) -> None:
            state.latest = update
            for queue in list(state.subscribers):
                queue.put_nowait(update)

        try:
            await execute_run(
                maker=state.maker,
                provider=provider,
                scope=scope,
                target_id=target_id,
                config=config,
                run_id=state.run_id,
                progress=on_progress,
                is_cancelled=lambda: state.cancelled,
            )
        except Exception as exc:  # noqa: BLE001 — surface any failure to the client
            log.exception("translation.run_failed", run_id=state.run_id)
            self._mark_failed(state, str(exc))
            on_progress(
                RunUpdate(
                    status=RunStatus.FAILED.value,
                    segments_total=state.latest.segments_total,
                    segments_done=state.latest.segments_done,
                    prompt_tokens=state.latest.prompt_tokens,
                    completion_tokens=state.latest.completion_tokens,
                    cost=state.latest.cost,
                    error=str(exc),
                )
            )
        finally:
            state.finished.set()

    def _mark_failed(self, state: _RunState, error: str) -> None:
        with state.maker.begin() as session:
            run = session.get(TranslationRun, state.run_id)
            if run is not None:
                run.status = RunStatus.FAILED.value
                run.error = error

    def cancel(self, run_id: int) -> bool:
        state = self._runs.get(run_id)
        if state is None or state.finished.is_set():
            return False
        state.cancelled = True
        return True

    def status(self, run_id: int) -> RunUpdate:
        state = self._runs.get(run_id)
        if state is None:
            raise RunNotFoundError(str(run_id))
        return state.latest

    def active_run_for_chapter(self, chapter_id: int) -> int | None:
        """Run id of a non-finished run covering this chapter (chapter or book scope)."""
        for run_id, state in self._runs.items():
            if state.finished.is_set():
                continue
            if state.scope == "book" or (
                state.scope == "chapter" and state.target_id == chapter_id
            ):
                return run_id
        return None

    async def events(self, run_id: int) -> AsyncIterator[RunUpdate]:
        state = self._runs.get(run_id)
        if state is None:
            raise RunNotFoundError(str(run_id))
        queue: asyncio.Queue[RunUpdate] = asyncio.Queue()
        state.subscribers.add(queue)
        try:
            yield state.latest
            if state.latest.status in _TERMINAL:
                return
            while True:
                update = await queue.get()
                yield update
                if update.status in _TERMINAL:
                    return
        finally:
            state.subscribers.discard(queue)

    async def wait(self, run_id: int) -> RunUpdate:
        """Await run completion (used by tests and synchronous callers)."""
        state = self._runs.get(run_id)
        if state is None:
            raise RunNotFoundError(str(run_id))
        await state.finished.wait()
        return state.latest


@cache
def get_run_manager() -> RunManager:
    return RunManager()
