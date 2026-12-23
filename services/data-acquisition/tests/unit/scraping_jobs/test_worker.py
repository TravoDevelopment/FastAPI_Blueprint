"""Worker-level tests for retry dispatch and terminal parent failure handling."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.modules.scraping_jobs.domain.value_objects import ParentExecutionStatus, ScrapingJobStatus
from app.worker import EXECUTION_BATCH_SIZE, MAX_TRIES, dispatch_due_retries, execute_parent


class _SessionScope:
    async def __aenter__(self) -> None:
        return None

    async def __aexit__(self, *_exc: object) -> bool:
        return False


class _Database:
    def session_scope(self) -> _SessionScope:
        return _SessionScope()


class _ParentUseCases:
    def __init__(self, *, execute_error: Exception | None = None, fail_error: Exception | None = None) -> None:
        self.execute_scheduled = AsyncMock(side_effect=execute_error)
        self.fail_execution = AsyncMock(side_effect=fail_error)
        self.execute_retry = AsyncMock()


class _JobUseCases:
    def __init__(self, jobs: list[object]) -> None:
        self.list_retries_due = AsyncMock(return_value=jobs)
        self.list_by_parent = AsyncMock(return_value=[])
        self.execute = AsyncMock()


class _ScrapingJobs:
    def __init__(self, *, job_use_cases: _JobUseCases, parent_use_cases: _ParentUseCases) -> None:
        self._job_use_cases = job_use_cases
        self._parent_use_cases = parent_use_cases

    def use_cases(self) -> _JobUseCases:
        return self._job_use_cases

    def parent_execution_use_cases(self) -> _ParentUseCases:
        return self._parent_use_cases


class _Container:
    def __init__(self, scraping_jobs: _ScrapingJobs) -> None:
        self.scraping_jobs = scraping_jobs
        self._db = _Database()

    def db(self) -> _Database:
        return self._db


def _context(*, job_try: int, parent_use_cases: _ParentUseCases) -> dict[str, object]:
    container = _Container(_ScrapingJobs(job_use_cases=_JobUseCases([]), parent_use_cases=parent_use_cases))
    return {"container": container, "job_try": job_try}


async def test_execute_parent_records_terminal_failure_on_last_attempt() -> None:
    """The final failed attempt marks the parent and occurrence failed before re-raising."""
    parent_id = uuid4()
    parent_use_cases = _ParentUseCases(execute_error=RuntimeError("boom"))

    with pytest.raises(RuntimeError, match="boom"):
        await execute_parent(_context(job_try=MAX_TRIES, parent_use_cases=parent_use_cases), str(parent_id))

    parent_use_cases.fail_execution.assert_awaited_once_with(
        parent_id,
        error_code="worker_execution_failed",
    )


async def test_execute_parent_records_failure_on_first_exception() -> None:
    """ARQ does not retry plain exceptions, so the first attempt already records failure."""
    parent_id = uuid4()
    parent_use_cases = _ParentUseCases(execute_error=RuntimeError("boom"))

    with pytest.raises(RuntimeError, match="boom"):
        await execute_parent(
            _context(job_try=MAX_TRIES - 1, parent_use_cases=parent_use_cases),
            str(parent_id),
        )

    parent_use_cases.fail_execution.assert_awaited_once_with(
        parent_id,
        error_code="worker_execution_failed",
    )


async def test_execute_parent_keeps_pending_state_when_cancelled_before_last_attempt() -> None:
    """ARQ retries cancelled jobs, so an interrupted shutdown leaves the execution in progress."""
    parent_use_cases = _ParentUseCases(execute_error=asyncio.CancelledError())

    with pytest.raises(asyncio.CancelledError):
        await execute_parent(
            _context(job_try=MAX_TRIES - 1, parent_use_cases=parent_use_cases),
            str(uuid4()),
        )

    parent_use_cases.fail_execution.assert_not_awaited()


async def test_execute_parent_records_timeout_before_arq_deadline(monkeypatch: pytest.MonkeyPatch) -> None:
    """The inner deadline records a timeout failure before ARQ's own timeout fires."""
    parent_id = uuid4()
    parent_use_cases = _ParentUseCases()

    async def _hang(*_args: object, **_kwargs: object) -> None:
        await asyncio.sleep(5)

    parent_use_cases.execute_scheduled = AsyncMock(side_effect=_hang)
    monkeypatch.setattr("app.worker.EXECUTION_DEADLINE_SECONDS", 0.01)

    with pytest.raises(TimeoutError):
        await execute_parent(_context(job_try=1, parent_use_cases=parent_use_cases), str(parent_id))

    parent_use_cases.fail_execution.assert_awaited_once_with(
        parent_id,
        error_code="worker_execution_timeout",
    )


async def test_execute_parent_keeps_original_error_when_failure_recording_fails() -> None:
    """A failure while persisting the terminal state does not mask the original error."""
    parent_use_cases = _ParentUseCases(
        execute_error=RuntimeError("execution failed"),
        fail_error=RuntimeError("database unavailable"),
    )

    with pytest.raises(RuntimeError, match="execution failed"):
        await execute_parent(_context(job_try=MAX_TRIES, parent_use_cases=parent_use_cases), str(uuid4()))


async def test_dispatch_due_retries_delegates_to_parent_reconciliation() -> None:
    """Retry dispatch goes through the parent use cases so the occurrence is closed."""
    job = SimpleNamespace(id=uuid4())
    job_use_cases = _JobUseCases([job])
    parent_use_cases = _ParentUseCases()
    container = _Container(_ScrapingJobs(job_use_cases=job_use_cases, parent_use_cases=parent_use_cases))

    count = await dispatch_due_retries({"container": container})

    assert count == 1
    parent_use_cases.execute_retry.assert_awaited_once_with(job.id)
    job_use_cases.execute.assert_not_awaited()


async def test_execute_parent_processes_multiple_batches_until_terminal() -> None:
    """Multiple batches run in separate session scopes while queued jobs remain."""
    parent_id = uuid4()
    running_parent = SimpleNamespace(id=parent_id, status=ParentExecutionStatus.RUNNING)
    succeeded_parent = SimpleNamespace(id=parent_id, status=ParentExecutionStatus.SUCCEEDED)
    parent_use_cases = _ParentUseCases()
    parent_use_cases.execute_scheduled = AsyncMock(side_effect=[running_parent, succeeded_parent])
    job_use_cases = _JobUseCases([])
    job_use_cases.list_by_parent = AsyncMock(return_value=[SimpleNamespace(status=ScrapingJobStatus.QUEUED)])
    container = _Container(_ScrapingJobs(job_use_cases=job_use_cases, parent_use_cases=parent_use_cases))

    await execute_parent({"container": container, "job_try": 1}, str(parent_id))

    assert parent_use_cases.execute_scheduled.await_count == 2
    parent_use_cases.execute_scheduled.assert_awaited_with(parent_id, batch_size=EXECUTION_BATCH_SIZE)
