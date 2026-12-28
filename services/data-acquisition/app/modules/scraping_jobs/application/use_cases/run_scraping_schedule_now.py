"""ADMIN USE CASE: start a schedule's run immediately and hand it to the worker."""

from collections.abc import Callable
from datetime import UTC, datetime
from uuid import UUID

from app.modules.scraping_jobs.application.ports import (
    EventPublisher,
    ParentExecutionQueue,
    ParentExecutionRepository,
    ScrapingScheduleRepository,
)
from app.modules.scraping_jobs.domain.entities import ParentExecution
from app.modules.scraping_jobs.domain.policies import ensure_schedule_can_run_now
from app.modules.scraping_jobs.domain.value_objects import TriggerType

Clock = Callable[[], datetime]


def utc_now() -> datetime:
    return datetime.now(UTC)


class RunScrapingScheduleNow:
    """Creates a manual parent execution for a schedule and queues it asynchronously."""

    def __init__(
        self,
        repository: ScrapingScheduleRepository,
        parent_execution_repository: ParentExecutionRepository,
        events: EventPublisher,
        queue: ParentExecutionQueue,
        clock: Clock = utc_now,
    ) -> None:
        self.repository = repository
        self.parent_execution_repository = parent_execution_repository
        self.events = events
        self.queue = queue
        self.clock = clock

    async def run(self, schedule_id: UUID) -> ParentExecution:
        """Runs a non-deleted schedule now, regardless of its enabled state."""
        schedule = await self.repository.get(schedule_id)
        ensure_schedule_can_run_now(schedule)

        parent = ParentExecution.start(
            trigger_type=TriggerType.MANUAL,
            schedule_id=schedule.id,
            schedule_type=schedule.schedule_type,
            gn_identifiers=schedule.gn_identifiers,
            at=self.clock(),
        )
        await self.parent_execution_repository.add(parent)
        self.events.publish_after_commit(parent.pull_events())
        self.queue.enqueue_after_commit(parent.id)
        return parent
