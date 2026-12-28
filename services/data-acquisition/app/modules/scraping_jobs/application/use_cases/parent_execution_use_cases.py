"""Application orchestration for parent scraping executions."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from app.modules.scraping_jobs.application.ports import (
    DiscoverySnapshotRepository,
    EventPublisher,
    ParentExecutionRepository,
    PlaceDiscoveryPort,
    ScheduleOccurrenceRepository,
    ScrapingJobRepository,
    ScrapingScheduleRepository,
)
from app.modules.scraping_jobs.application.use_cases.scraping_job_use_cases import (
    FailScrapingJobCommand,
    ScrapingJobUseCases,
)
from app.modules.scraping_jobs.domain.entities import DiscoverySnapshotItem, ParentExecution, ScrapingJob
from app.modules.scraping_jobs.domain.policies import is_parent_execution_terminal
from app.modules.scraping_jobs.domain.value_objects import (
    TERMINAL_JOB_STATUSES,
    ParentExecutionStatus,
    ScheduleOccurrenceStatus,
    ScheduleType,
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
    schedule_type: ScheduleType = ScheduleType.FACILITY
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
        schedule_repository: ScrapingScheduleRepository | None = None,
        place_discovery: PlaceDiscoveryPort | None = None,
        clock: Clock = utc_now,
    ) -> None:
        self.repository = repository
        self.scraping_job_repository = scraping_job_repository
        self.occurrence_repository = occurrence_repository
        self.events = events
        self.discovery_snapshot_repository = discovery_snapshot_repository
        self.job_use_cases = job_use_cases
        self.schedule_repository = schedule_repository
        self.place_discovery = place_discovery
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
            schedule_type=command.schedule_type,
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
        schedule = await self.schedule_repository.get(schedule_id) if self.schedule_repository is not None else None
        now = self.clock()

        parent = ParentExecution.start(
            trigger_type=TriggerType.SCHEDULED,
            schedule_id=schedule_id,
            occurrence_id=occurrence_id,
            schedule_type=schedule.schedule_type if schedule is not None else ScheduleType.FACILITY,
            gn_identifiers=schedule.gn_identifiers if schedule is not None else (),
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
            schedule = (
                await self.schedule_repository.get(occurrence.schedule_id)
                if self.schedule_repository is not None
                else None
            )
            parent = ParentExecution.start(
                trigger_type=TriggerType.SCHEDULED,
                schedule_id=occurrence.schedule_id,
                occurrence_id=occurrence.id,
                schedule_type=schedule.schedule_type if schedule is not None else ScheduleType.FACILITY,
                gn_identifiers=schedule.gn_identifiers if schedule is not None else (),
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
        if parent.schedule_type is ScheduleType.PLACE and self.place_discovery is not None:
            for gn_identifier in parent.gn_identifiers:
                await self.place_discovery.discover_places(gn_identifier)
        discovery_snapshot = await self.discovery_snapshot_repository.get_discovery_snapshot(
            gn_identifiers=parent.gn_identifiers or None,
        )
        return await self.discover_and_create_jobs(
            parent_execution_id=parent_execution_id,
            discovery_snapshot=discovery_snapshot,
        )

    async def execute(self, parent_execution_id: UUID, *, batch_size: int | None = None) -> ParentExecution:
        """Executes remaining child jobs sequentially, in discovery order.

        Each job's outcome is recorded and the parent summary is recomputed
        before the next job starts. A job that ends non-terminal (retryable
        failure) stops the run so later jobs stay queued behind it. When
        ``batch_size`` is set, stops after processing at most that many
        non-terminal jobs so the caller can commit between batches.
        """
        if self.job_use_cases is None:
            raise RuntimeError("ScrapingJobUseCases is not configured for execution")

        parent = await self.repository.get(parent_execution_id)
        children = await self.scraping_job_repository.list_by_parent(parent.id)
        processed = 0
        for child in children:
            if child.status in TERMINAL_JOB_STATUSES:
                continue
            executed = await self.job_use_cases.execute(child.id)
            processed += 1
            parent.recompute_child_summary(
                child_jobs=await self.scraping_job_repository.list_by_parent(parent.id),
                at=self.clock(),
            )
            await self.repository.update(parent)
            self.events.publish_after_commit(parent.pull_events())
            if executed.status not in TERMINAL_JOB_STATUSES:
                break
            if batch_size is not None and processed >= batch_size:
                break
        else:
            if not children and parent.discovery_completed:
                parent.recompute_child_summary(child_jobs=[], at=self.clock())
                await self.repository.update(parent)
                self.events.publish_after_commit(parent.pull_events())
        return parent

    async def execute_scheduled(
        self,
        parent_execution_id: UUID,
        *,
        batch_size: int | None = None,
    ) -> ParentExecution:
        """Runs discovery once and the sequential child loop, then closes the occurrence."""
        parent = await self.repository.get(parent_execution_id)
        if not parent.discovery_completed:
            await self.discover_and_create_jobs_from_database(parent_execution_id=parent.id)
        parent = await self.execute(parent.id, batch_size=batch_size)
        await self._complete_occurrence(parent)
        return parent

    async def execute_retry(self, scraping_job_id: UUID) -> ParentExecution:
        """Resumes a due retry, runs any remaining queued siblings, and closes the occurrence."""
        job = await self.scraping_job_repository.get(scraping_job_id)
        parent = await self.execute(job.parent_execution_id)
        await self._complete_occurrence(parent)
        return parent

    async def fail_execution(
        self,
        parent_execution_id: UUID,
        *,
        error_code: str = "worker_execution_failed",
    ) -> ParentExecution:
        """Marks a parent and its unfinished children failed after the worker gives up."""
        if self.job_use_cases is None:
            raise RuntimeError("ScrapingJobUseCases is not configured for execution")

        parent = await self.repository.get(parent_execution_id)
        if is_parent_execution_terminal(parent.status):
            await self._complete_occurrence(parent)
            return parent

        for child in await self.scraping_job_repository.list_by_parent(parent.id):
            if child.status not in TERMINAL_JOB_STATUSES:
                await self.job_use_cases.fail(
                    child.id,
                    FailScrapingJobCommand(error_code=error_code, retryable=False),
                )

        now = self.clock()
        if parent.discovery_completed:
            parent.recompute_child_summary(
                child_jobs=await self.scraping_job_repository.list_by_parent(parent.id),
                at=now,
            )
        else:
            parent.fail(at=now)

        await self.repository.update(parent)
        self.events.publish_after_commit(parent.pull_events())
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
