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
from app.modules.scraping_jobs.domain.policies import is_parent_execution_terminal
from app.modules.scraping_jobs.domain.value_objects import (
    TERMINAL_JOB_STATUSES,
    ParentExecutionStatus,
    ScheduleOccurrenceStatus,
    TriggerType,
)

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
    gn_identifiers: tuple[str, ...] = ()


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

    async def get(self, parent_execution_id: UUID) -> ParentExecution:
        """Loads one parent execution."""
        return await self.repository.get(parent_execution_id)

    async def list_all(self) -> list[ParentExecution]:
        """Lists every parent execution."""
        return await self.repository.list_all()

    async def start(
        self,
        command: StartParentExecutionCommand,
    ) -> ParentExecution:
        """Starts a parent execution and publishes its started event."""
        parent = ParentExecution.start(
            trigger_type=command.trigger_type,
            schedule_id=command.schedule_id,
            occurrence_id=command.occurrence_id,
            gn_identifiers=command.gn_identifiers,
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

    async def claim_due_occurrences(self) -> list[ParentExecution]:
        """Claims pending occurrences whose due time has arrived and starts their parents."""
        now = self.clock()
        parents: list[ParentExecution] = []
        for occurrence in await self.occurrence_repository.list_due(at=now):
            parent = ParentExecution.start(
                trigger_type=TriggerType.SCHEDULED,
                schedule_id=occurrence.schedule_id,
                occurrence_id=occurrence.id,
                at=now,
            )
            await self.repository.add(parent)
            occurrence.claim(parent_execution_id=parent.id, at=now)
            occurrence.start_processing(at=now)
            await self.occurrence_repository.update(occurrence)
            self.events.publish_after_commit(parent.pull_events())
            parents.append(parent)
        return parents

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
        parent = await self.repository.get(parent_execution_id)
        discovery_snapshot = await self.discovery_snapshot_repository.get_discovery_snapshot(
            gn_identifiers=parent.gn_identifiers or None,
        )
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

    async def execute_scheduled(self, parent_execution_id: UUID) -> ParentExecution:
        """Runs discovery once and the sequential child loop, then closes the occurrence."""
        parent = await self.repository.get(parent_execution_id)
        if not parent.discovery_completed:
            await self.discover_and_create_jobs_from_database(parent_execution_id=parent.id)
        parent = await self.execute(parent.id)
        await self._complete_occurrence(parent)
        return parent

    async def _complete_occurrence(self, parent: ParentExecution) -> None:
        if parent.occurrence_id is None or not is_parent_execution_terminal(parent.status):
            return
        occurrence = await self.occurrence_repository.get(parent.occurrence_id)
        if occurrence.status in {ScheduleOccurrenceStatus.COMPLETED, ScheduleOccurrenceStatus.FAILED}:
            return
        if parent.status is ParentExecutionStatus.SUCCEEDED:
            occurrence.complete_with_parent(parent_execution_id=parent.id, at=self.clock())
        else:
            occurrence.mark_failed(at=self.clock())
        await self.occurrence_repository.update(occurrence)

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
