"""ADAPTER for the `ParentExecutionQueue` port backed by ARQ on Redis."""

from uuid import UUID

from arq import create_pool
from arq.connections import RedisSettings
from platform_kit.database import UnitOfWork

from app.core.config import config
from app.core.logging import logger
from app.modules.scraping_jobs.application.ports import ParentExecutionQueue


class ArqParentExecutionQueue(ParentExecutionQueue):
    """Enqueues the worker's `execute_parent` task after the request commits.

    When Redis is not configured (local development), enqueuing is a no-op:
    the parent execution is still created and visible in the UI, but it is
    not handed to the background worker until Redis is available.
    """

    def __init__(self, uow: UnitOfWork) -> None:
        self.uow = uow

    def enqueue_after_commit(self, parent_execution_id: UUID) -> None:
        if not config.REDIS_URL:
            logger.warning(
                "parent_execution_queue_unavailable",
                reason="REDIS_URL not configured",
                parent_execution_id=str(parent_execution_id),
            )
            return
        self.uow.after_commit(self.enqueue, parent_execution_id)

    async def enqueue(self, parent_execution_id: UUID) -> None:
        pool = await create_pool(RedisSettings.from_dsn(config.REDIS_URL or "redis://localhost:6379/0"))
        try:
            await pool.enqueue_job(
                "execute_parent",
                str(parent_execution_id),
                _job_id=f"parent:{parent_execution_id}",
            )
        finally:
            await pool.aclose()
