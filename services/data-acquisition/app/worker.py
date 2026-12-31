"""
Background worker (ARQ on Redis). Run with:  uv run arq app.worker.WorkerSettings

- Creates due occurrences for enabled scraping schedules and advances each schedule.
- Claims due occurrences and enqueues one parent execution per occurrence.
- Executes a parent's discovery and sequential child jobs, then closes its occurrence.
- Runs retryable child jobs whose retry time has arrived.

Every task opens its own unit of work (`db.session_scope()`), never sharing a transaction with a request.
"""

import asyncio
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from arq import cron
from arq.connections import RedisSettings
from platform_kit.logging import setup_logging

from app import models as _models  # noqa: F401  (registers every module's ORM models)
from app.container import Container
from app.core.config import config
from app.core.logging import logger
from app.modules.scraping_jobs.domain.exceptions import PreviousJobNotFinished
from app.modules.scraping_jobs.domain.policies import is_parent_execution_terminal
from app.modules.scraping_jobs.domain.value_objects import ScrapingJobStatus

setup_logging(
    service=config.SERVICE_NAME,
    version=config.APP_VERSION,
    environment=config.ENVIRONMENT,
    level=config.LOG_LEVEL,
)

MAX_TRIES = 3
EXECUTION_BATCH_SIZE = 10
JOB_TIMEOUT_SECONDS = 70 * 60
# Kept below the ARQ job timeout so the failure is recorded before ARQ cancels the task.
EXECUTION_DEADLINE_SECONDS = JOB_TIMEOUT_SECONDS - 120


async def startup(ctx: dict[str, Any]) -> None:
    ctx["container"] = Container()
    logger.info("worker_started")


async def shutdown(ctx: dict[str, Any]) -> None:
    container: Container = ctx["container"]
    await container.source_registry.graph_repository().close()
    await container.db().close()
    logger.info("worker_stopped")


async def dispatch_due_schedules(ctx: dict[str, Any]) -> int:
    """Creates pending occurrences for due schedules and advances their next run."""
    container: Container = ctx["container"]
    async with container.db().session_scope():
        occurrences = await container.scraping_jobs.scraping_schedule_use_cases().create_due_occurrences()
    return len(occurrences)


async def dispatch_due_occurrences(ctx: dict[str, Any]) -> int:
    """Claims due occurrences and enqueues one parent execution for each."""
    container: Container = ctx["container"]
    async with container.db().session_scope():
        parents = await container.scraping_jobs.parent_execution_use_cases().claim_due_occurrences()
        parent_ids = [str(parent.id) for parent in parents]
    for parent_id in parent_ids:
        await ctx["redis"].enqueue_job("execute_parent", parent_id, _job_id=f"parent:{parent_id}")
    return len(parent_ids)


async def dispatch_due_retries(ctx: dict[str, Any]) -> int:
    """Executes retryable jobs whose retry time has arrived."""
    container: Container = ctx["container"]
    async with container.db().session_scope():
        jobs = await container.scraping_jobs.use_cases().list_retries_due()
        job_ids = [job.id for job in jobs]
    for job_id in job_ids:
        try:
            async with container.db().session_scope():
                await container.scraping_jobs.parent_execution_use_cases().execute_retry(job_id)
        except PreviousJobNotFinished:
            logger.info("retry_blocked_by_previous_job", scraping_job_id=str(job_id))
    return len(job_ids)


async def _run_parent(container: Container, parent_uuid: UUID) -> None:
    while True:
        async with container.db().session_scope():
            parent = await container.scraping_jobs.parent_execution_use_cases().execute_scheduled(
                parent_uuid,
                batch_size=EXECUTION_BATCH_SIZE,
            )
        if is_parent_execution_terminal(parent.status):
            break
        async with container.db().session_scope():
            jobs = await container.scraping_jobs.use_cases().list_by_parent(parent_uuid)
        has_queued = any(job.status is ScrapingJobStatus.QUEUED for job in jobs)
        has_retryable = any(job.status is ScrapingJobStatus.RETRYABLE_FAILURE for job in jobs)
        if not has_queued or has_retryable:
            break


async def _record_execution_failure(
    container: Container,
    parent_uuid: UUID,
    parent_id: str,
    job_try: int,
    error_code: str,
) -> None:
    logger.error(
        "parent_execution_failed",
        parent_execution_id=parent_id,
        job_try=job_try,
        error_code=error_code,
    )
    try:
        async with container.db().session_scope():
            await container.scraping_jobs.parent_execution_use_cases().fail_execution(
                parent_uuid,
                error_code=error_code,
            )
    except Exception:
        logger.exception(
            "parent_execution_failure_recording_failed",
            parent_execution_id=parent_id,
        )


async def execute_parent(ctx: dict[str, Any], parent_id: str) -> None:
    """Runs discovery once, executes the sequential child loop, and closes the occurrence.

    Failures are recorded on the parent execution before the job ends: ARQ only retries
    cancelled jobs, so an exception (or a timeout) ends the job immediately and would
    otherwise leave the execution and its occurrence stuck in progress.
    """
    container: Container = ctx["container"]
    parent_uuid = UUID(parent_id)
    job_try = int(ctx.get("job_try", 1))
    try:
        async with asyncio.timeout(EXECUTION_DEADLINE_SECONDS):
            await _run_parent(container, parent_uuid)
    except TimeoutError:
        await _record_execution_failure(
            container,
            parent_uuid,
            parent_id,
            job_try,
            "worker_execution_timeout",
        )
        raise
    except (Exception, asyncio.CancelledError) as exc:
        if isinstance(exc, asyncio.CancelledError) and job_try < MAX_TRIES:
            # Worker shutdown/abort: ARQ will run the job again, so leave it in progress.
            raise
        await _record_execution_failure(
            container,
            parent_uuid,
            parent_id,
            job_try,
            "worker_execution_failed",
        )
        raise


async def process_outbox_events(ctx: dict[str, Any]) -> int:
    """Consumes pending source_registry outbox events for pgvector and Neo4j indexing."""
    container: Container = ctx["container"]
    now = datetime.now(UTC)
    async with container.db().session_scope():
        outbox_repo = container.source_registry.outbox_repository()
        events = await outbox_repo.claim_due_events(limit=config.OUTBOX_BATCH_SIZE, now=now)

    if not events:
        return 0

    processed_count = 0
    for event in events:
        try:
            async with container.db().session_scope():
                use_cases = container.source_registry.use_cases()
                if event.event_type == "DestinationApproved":
                    await use_cases.index_approved_destination(event.aggregate_id)
                elif event.event_type == "FacilityApproved":
                    await use_cases.index_approved_facility(event.aggregate_id)
                await container.source_registry.outbox_repository().mark_processed(event.id, at=datetime.now(UTC))
                processed_count += 1
        except Exception as exc:
            logger.exception(
                "outbox_event_processing_failed", outbox_event_id=str(event.id), event_type=event.event_type
            )
            async with container.db().session_scope():
                await container.source_registry.outbox_repository().mark_retry_or_failed(
                    event.id,
                    error=str(exc),
                    next_retry_at=datetime.now(UTC),
                    at=datetime.now(UTC),
                )
    return processed_count


class WorkerSettings:
    functions: list[Any] = [execute_parent]
    cron_jobs = [
        cron(dispatch_due_schedules, second={0}, unique=True, run_at_startup=True),
        cron(dispatch_due_occurrences, second={10}, unique=True),
        cron(dispatch_due_retries, second={30}, unique=True),
        cron(process_outbox_events, second={15, 45}, unique=True),
    ]
    on_startup = startup
    on_shutdown = shutdown
    redis_settings = RedisSettings.from_dsn(config.REDIS_URL or "redis://localhost:6379/0")
    max_tries = MAX_TRIES
    job_timeout = JOB_TIMEOUT_SECONDS
    keep_result = 3600
    health_check_interval = 30
