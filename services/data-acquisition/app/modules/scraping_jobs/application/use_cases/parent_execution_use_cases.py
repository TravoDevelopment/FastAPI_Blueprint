"""Application orchestration for parent scraping executions."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from app.modules.scraping_jobs.application.ports import (
    DiscoverySnapshotRepository,
    EventPublisher,
    ParentExecutionRepository,
    ScheduleOccurrenceRepository,
    ScrapingJobRepository,
)
from app.modules.scraping_jobs.application.use_cases.scraping_job_use_cases import ScrapingJobUseCases
from app.modules.scraping_jobs.domain.entities import DiscoverySnapshotItem, ParentExecution, ScrapingJob
from app.modules.scraping_jobs.domain.value_objects import TERMINAL_JOB_STATUSES, TriggerType

Clock = Callable[[], datetime]


def utc_now() -> datetime:
    """Returns the current timezone-aware UTC time."""
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class StartParentExecutionCommand:
    """Input for starting a manual or scheduled parent execution."""

    trigger_type: TriggerType
    schedule_id: UUID | None = None
    occurrence_id: UUID | None = None


class ParentExecutionUseCases:
    """Coordinates discovery, child creation, and parent reconciliation."""

    def __init__(
        self,
        repository: ParentExecutionRepository,
        scraping_job_repository: ScrapingJobRepository,
        occurrence_repository: ScheduleOccurrenceRepository,
        events: EventPublisher,
        discovery_snapshot_repository: DiscoverySnapshotRepository,
        job_use_cases: ScrapingJobUseCases | None = None,
        clock: Clock = utc_now,
    ) -> None:
        self.repository = repository
        self.scraping_job_repository = scraping_job_repository
        self.occurrence_repository = occurrence_repository
        self.events = events
        self.discovery_snapshot_repository = discovery_snapshot_repository
        self.job_use_cases = job_use_cases
        self.clock = clock

    async def start(
        self,
        command: StartParentExecutionCommand,
    ) -> ParentExecution:
        """Starts a parent execution and publishes its started event."""
        parent = ParentExecution.start(
            trigger_type=command.trigger_type,
            schedule_id=command.schedule_id,
            occurrence_id=command.occurrence_id,
            at=self.clock(),
        )
        await self.repository.add(parent)
        self.events.publish_after_commit(parent.pull_events())
        return parent

    async def claim_scheduled_occurrence(
        self,
        *,
        occurrence_id: UUID,
        schedule_id: UUID,
    ) -> ParentExecution:
        """Claims an occurrence and starts its scheduled parent execution."""
        occurrence = await self.occurrence_repository.get(occurrence_id)
        now = self.clock()

        parent = ParentExecution.start(
            trigger_type=TriggerType.SCHEDULED,
            schedule_id=schedule_id,
            occurrence_id=occurrence_id,
            at=now,
        )
        await self.repository.add(parent)

        occurrence.claim(parent_execution_id=parent.id, at=now)
        await self.occurrence_repository.update(occurrence)
        self.events.publish_after_commit(parent.pull_events())
        return parent

    async def discover_and_create_jobs(
        self,
        *,
        parent_execution_id: UUID,
        discovery_snapshot: Sequence[DiscoverySnapshotItem],
    ) -> list[ScrapingJob]:
        """Creates child jobs from an already-discovered external snapshot."""
        parent = await self.repository.get(parent_execution_id)
        jobs = parent.create_child_jobs(
            discovery_snapshot=discovery_snapshot,
            at=self.clock(),
        )
        await self.scraping_job_repository.add_many(jobs)
        await self.repository.update(parent)
        self.events.publish_after_commit(parent.pull_events())
        return jobs

    async def discover_and_create_jobs_from_database(
        self,
        *,
        parent_execution_id: UUID,
    ) -> list[ScrapingJob]:
        """
        Creates child jobs from a database discovery snapshot.

        Reads every destination (place) crossed with every active facility
        category from the backend database through the snapshot port.
        """
        discovery_snapshot = await self.discovery_snapshot_repository.get_discovery_snapshot()
        return await self.discover_and_create_jobs(
            parent_execution_id=parent_execution_id,
            discovery_snapshot=discovery_snapshot,
        )

    async def execute(self, parent_execution_id: UUID) -> ParentExecution:
        """Executes every remaining child job sequentially, in discovery order.

        Each job's outcome is recorded and the parent summary is recomputed
        before the next job starts. A job that ends non-terminal (retryable
        failure) stops the run so later jobs stay queued behind it.
        """
        if self.job_use_cases is None:
            raise RuntimeError("ScrapingJobUseCases is not configured for execution")

        parent = await self.repository.get(parent_execution_id)
        children = await self.scraping_job_repository.list_by_parent(parent.id)
        for child in children:
            if child.status in TERMINAL_JOB_STATUSES:
                continue
            executed = await self.job_use_cases.execute(child.id)
            parent.recompute_child_summary(
                child_jobs=await self.scraping_job_repository.list_by_parent(parent.id),
                at=self.clock(),
            )
            await self.repository.update(parent)
            self.events.publish_after_commit(parent.pull_events())
            if executed.status not in TERMINAL_JOB_STATUSES:
                break
        else:
            if not children and parent.discovery_completed:
                parent.recompute_child_summary(child_jobs=[], at=self.clock())
                await self.repository.update(parent)
                self.events.publish_after_commit(parent.pull_events())
        return parent

    async def reconcile_summary(
        self,
        *,
        parent_execution_id: UUID,
    ) -> ParentExecution:
        """Recomputes the parent summary from its persisted child jobs."""
        parent = await self.repository.get(parent_execution_id)
        child_jobs = await self.scraping_job_repository.list_by_parent(parent.id)
        parent.recompute_child_summary(
            child_jobs=child_jobs,
            at=self.clock(),
        )
        await self.repository.update(parent)
        self.events.publish_after_commit(parent.pull_events())
        return parent
