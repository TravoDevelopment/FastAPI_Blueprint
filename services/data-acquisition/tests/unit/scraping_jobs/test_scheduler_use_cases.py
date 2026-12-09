"""Use-case tests for automatic schedule, occurrence and retry dispatch."""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.modules.scraping_jobs.application.ports import (
    DiscoverySnapshotRepository,
    ParentExecutionRepository,
    ScheduleOccurrenceRepository,
    ScrapingJobRepository,
    ScrapingScheduleRepository,
)
from app.modules.scraping_jobs.application.use_cases import ParentExecutionUseCases, ScrapingScheduleUseCases
from app.modules.scraping_jobs.domain.entities import (
    DiscoverySnapshotItem,
    ParentExecution,
    ScheduleOccurrence,
    ScrapingJob,
    ScrapingSchedule,
)
from app.modules.scraping_jobs.domain.value_objects import (
    OccurrenceKey,
    ParentExecutionStatus,
    ScheduleFrequency,
    ScheduleName,
    ScheduleOccurrenceStatus,
    ScrapingJobStatus,
    TriggerType,
)

NOW = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)
DUE_AT = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)


@pytest.fixture(scope="function")  # noqa: PT003
def schedule_repositories() -> tuple[AsyncMock, AsyncMock]:
    """Provide isolated async doubles for schedule and occurrence persistence."""
    return AsyncMock(spec=ScrapingScheduleRepository), AsyncMock(spec=ScheduleOccurrenceRepository)


@pytest.fixture(scope="function")  # noqa: PT003
def parent_repositories() -> tuple[AsyncMock, AsyncMock, AsyncMock, AsyncMock, AsyncMock]:
    """Provide isolated async doubles for parent execution use cases."""
    return (
        AsyncMock(spec=ParentExecutionRepository),
        AsyncMock(spec=ScrapingJobRepository),
        AsyncMock(spec=ScheduleOccurrenceRepository),
        AsyncMock(),
        AsyncMock(spec=DiscoverySnapshotRepository),
    )


def _schedule() -> ScrapingSchedule:
    return ScrapingSchedule(
        id=uuid4(),
        name=ScheduleName("Weekly scrape"),
        frequency=ScheduleFrequency.WEEKLY,
        interval_days=7,
        next_run_at=DUE_AT,
        gn_identifiers=("GN-001",),
        is_enabled=True,
    )


async def test_create_due_occurrences_advances_each_schedule(
    schedule_repositories: tuple[AsyncMock, AsyncMock],
) -> None:
    """A due schedule gets one occurrence and its next run moves by the interval."""
    schedule_repository, occurrence_repository = schedule_repositories
    schedule = _schedule()
    schedule_repository.list_enabled_due.return_value = [schedule]
    schedule_repository.get.return_value = schedule
    occurrence_repository.get_by_key.return_value = None
    use_cases = ScrapingScheduleUseCases(
        repository=schedule_repository,
        occurrence_repository=occurrence_repository,
        clock=lambda: NOW,
    )

    occurrences = await use_cases.create_due_occurrences()

    assert len(occurrences) == 1
    assert occurrences[0].schedule_id == schedule.id
    assert occurrences[0].occurrence_key.value == DUE_AT.isoformat()
    assert schedule.next_run_at == DUE_AT + timedelta(days=7)
    occurrence_repository.add.assert_awaited_once_with(occurrences[0])
    schedule_repository.update.assert_awaited_once_with(schedule)


async def test_create_due_occurrences_advances_past_existing_occurrence(
    schedule_repositories: tuple[AsyncMock, AsyncMock],
) -> None:
    """An occurrence already created for the same run is not created again but the schedule advances."""
    schedule_repository, occurrence_repository = schedule_repositories
    schedule = _schedule()
    schedule_repository.list_enabled_due.return_value = [schedule]
    occurrence_repository.get_by_key.return_value = ScheduleOccurrence(
        id=uuid4(),
        schedule_id=schedule.id,
        occurrence_key=OccurrenceKey(DUE_AT.isoformat()),
        due_at=DUE_AT,
    )
    use_cases = ScrapingScheduleUseCases(
        repository=schedule_repository,
        occurrence_repository=occurrence_repository,
        clock=lambda: NOW,
    )

    occurrences = await use_cases.create_due_occurrences()

    assert occurrences == []
    occurrence_repository.add.assert_not_awaited()
    schedule_repository.update.assert_awaited_once_with(schedule)
    assert schedule.next_run_at == DUE_AT + timedelta(days=7)


async def test_create_due_occurrences_catches_up_missed_schedule_to_next_future_run(
    schedule_repositories: tuple[AsyncMock, AsyncMock],
) -> None:
    """A schedule missed for multiple intervals runs once and jumps to the next future occurrence."""
    schedule_repository, occurrence_repository = schedule_repositories
    missed_due = NOW - timedelta(days=20)
    schedule = ScrapingSchedule(
        id=uuid4(),
        name=ScheduleName("Missed weekly scrape"),
        frequency=ScheduleFrequency.WEEKLY,
        interval_days=7,
        next_run_at=missed_due,
        gn_identifiers=("GN-001",),
        is_enabled=True,
    )
    schedule_repository.list_enabled_due.return_value = [schedule]
    schedule_repository.get.return_value = schedule
    occurrence_repository.get_by_key.return_value = None
    use_cases = ScrapingScheduleUseCases(
        repository=schedule_repository,
        occurrence_repository=occurrence_repository,
        clock=lambda: NOW,
    )

    occurrences = await use_cases.create_due_occurrences()

    assert len(occurrences) == 1
    assert schedule.next_run_at > NOW
    assert schedule.next_run_at == missed_due + timedelta(days=21)


async def test_claim_due_occurrences_claims_and_starts_processing(
    parent_repositories: tuple[AsyncMock, AsyncMock, AsyncMock, AsyncMock, AsyncMock],
) -> None:
    """A due pending occurrence is claimed by a scheduled parent and starts processing."""
    parent_repository, job_repository, occurrence_repository, events, snapshot_repository = parent_repositories
    schedule = _schedule()
    occurrence = ScheduleOccurrence(
        id=uuid4(),
        schedule_id=schedule.id,
        occurrence_key=OccurrenceKey(DUE_AT.isoformat()),
        due_at=DUE_AT,
    )
    schedule_repository = AsyncMock(spec=ScrapingScheduleRepository)
    schedule_repository.get.return_value = schedule
    occurrence_repository.list_due.return_value = [occurrence]
    use_cases = ParentExecutionUseCases(
        repository=parent_repository,
        scraping_job_repository=job_repository,
        occurrence_repository=occurrence_repository,
        events=events,
        discovery_snapshot_repository=snapshot_repository,
        schedule_repository=schedule_repository,
        clock=lambda: NOW,
    )

    parents = await use_cases.claim_due_occurrences()

    assert len(parents) == 1
    assert parents[0].trigger_type is TriggerType.SCHEDULED
    assert parents[0].schedule_id == schedule.id
    assert parents[0].gn_identifiers == ("GN-001",)
    assert occurrence.parent_execution_id == parents[0].id
    assert occurrence.status is ScheduleOccurrenceStatus.PROCESSING
    parent_repository.add.assert_awaited_once_with(parents[0])
    occurrence_repository.update.assert_awaited_once_with(occurrence)


async def test_execute_scheduled_completes_occurrence_after_children(
    parent_repositories: tuple[AsyncMock, AsyncMock, AsyncMock, AsyncMock, AsyncMock],
) -> None:
    """A scheduled parent with no children succeeds and its occurrence completes."""
    parent_repository, job_repository, occurrence_repository, events, snapshot_repository = parent_repositories
    occurrence = ScheduleOccurrence(
        id=uuid4(),
        schedule_id=uuid4(),
        occurrence_key=OccurrenceKey(DUE_AT.isoformat()),
        due_at=DUE_AT,
        status=ScheduleOccurrenceStatus.PROCESSING,
    )
    parent = ParentExecution(
        id=uuid4(),
        trigger_type=TriggerType.SCHEDULED,
        status=ParentExecutionStatus.RUNNING,
        schedule_id=occurrence.schedule_id,
        occurrence_id=occurrence.id,
        discovery_completed=True,
    )
    parent_repository.get.return_value = parent
    job_repository.list_by_parent.return_value = []
    occurrence_repository.get.return_value = occurrence
    use_cases = ParentExecutionUseCases(
        repository=parent_repository,
        scraping_job_repository=job_repository,
        occurrence_repository=occurrence_repository,
        events=events,
        discovery_snapshot_repository=snapshot_repository,
        job_use_cases=AsyncMock(),
        clock=lambda: NOW,
    )

    result = await use_cases.execute_scheduled(parent.id)

    assert result.status is ParentExecutionStatus.SUCCEEDED
    assert occurrence.status is ScheduleOccurrenceStatus.COMPLETED
    occurrence_repository.update.assert_awaited_once_with(occurrence)


def _occurrence(*, status: ScheduleOccurrenceStatus = ScheduleOccurrenceStatus.PROCESSING) -> ScheduleOccurrence:
    return ScheduleOccurrence(
        id=uuid4(),
        schedule_id=uuid4(),
        occurrence_key=OccurrenceKey(DUE_AT.isoformat()),
        due_at=DUE_AT,
        status=status,
    )


def _snapshot_items(count: int) -> list[DiscoverySnapshotItem]:
    return [
        DiscoverySnapshotItem(
            destination_id=uuid4(),
            place_name=f"Place {index}",
            latitude=7.29,
            longitude=80.63,
            category_id=uuid4(),
            category_code="ACCOMMODATION_FACILITIES",
            facility_category_name="Accommodation",
        )
        for index in range(1, count + 1)
    ]


def _parent_with_jobs(count: int) -> tuple[ParentExecution, list[ScrapingJob]]:
    parent = ParentExecution.start(
        trigger_type=TriggerType.SCHEDULED,
        schedule_id=uuid4(),
        gn_identifiers=("GN-001",),
        at=NOW,
    )
    jobs = parent.create_child_jobs(discovery_snapshot=_snapshot_items(count), at=NOW)
    return parent, list(jobs)


async def test_execute_retry_resumes_siblings_and_completes_occurrence(
    parent_repositories: tuple[AsyncMock, AsyncMock, AsyncMock, AsyncMock, AsyncMock],
) -> None:
    """A due retry runs the failed job, continues queued siblings, and closes the occurrence."""
    parent_repository, job_repository, occurrence_repository, events, snapshot_repository = parent_repositories
    occurrence = _occurrence()
    parent, jobs = _parent_with_jobs(2)
    parent.occurrence_id = occurrence.id
    first, second = jobs
    first.status = ScrapingJobStatus.RETRYABLE_FAILURE
    parent_repository.get.return_value = parent
    job_repository.get.return_value = first
    job_repository.list_by_parent.return_value = [first, second]
    occurrence_repository.get.return_value = occurrence
    job_use_cases = AsyncMock()

    async def _execute(job_id: object) -> object:
        target = first if job_id == first.id else second
        target.status = ScrapingJobStatus.SUCCEEDED
        return target

    job_use_cases.execute.side_effect = _execute
    use_cases = ParentExecutionUseCases(
        repository=parent_repository,
        scraping_job_repository=job_repository,
        occurrence_repository=occurrence_repository,
        events=events,
        discovery_snapshot_repository=snapshot_repository,
        job_use_cases=job_use_cases,
        clock=lambda: NOW,
    )

    result = await use_cases.execute_retry(first.id)

    assert [call.args[0] for call in job_use_cases.execute.await_args_list] == [first.id, second.id]
    assert result.status is ParentExecutionStatus.SUCCEEDED
    assert result.succeeded_count == 2
    assert occurrence.status is ScheduleOccurrenceStatus.COMPLETED


async def test_execute_retry_leaves_occurrence_processing_while_still_retryable(
    parent_repositories: tuple[AsyncMock, AsyncMock, AsyncMock, AsyncMock, AsyncMock],
) -> None:
    """A retry that fails again keeps the parent running and the occurrence processing."""
    parent_repository, job_repository, occurrence_repository, events, snapshot_repository = parent_repositories
    occurrence = _occurrence()
    parent, jobs = _parent_with_jobs(1)
    parent.occurrence_id = occurrence.id
    job = jobs[0]
    job.status = ScrapingJobStatus.RETRYABLE_FAILURE
    parent_repository.get.return_value = parent
    job_repository.get.return_value = job
    job_repository.list_by_parent.return_value = [job]
    occurrence_repository.get.return_value = occurrence
    job_use_cases = AsyncMock()

    async def _execute(_job_id: object) -> object:
        job.status = ScrapingJobStatus.RETRYABLE_FAILURE
        return job

    job_use_cases.execute.side_effect = _execute
    use_cases = ParentExecutionUseCases(
        repository=parent_repository,
        scraping_job_repository=job_repository,
        occurrence_repository=occurrence_repository,
        events=events,
        discovery_snapshot_repository=snapshot_repository,
        job_use_cases=job_use_cases,
        clock=lambda: NOW,
    )

    result = await use_cases.execute_retry(job.id)

    assert result.status is ParentExecutionStatus.RUNNING
    assert occurrence.status is ScheduleOccurrenceStatus.PROCESSING
    occurrence_repository.update.assert_not_awaited()


async def test_fail_execution_marks_unfinished_children_and_occurrence_failed(
    parent_repositories: tuple[AsyncMock, AsyncMock, AsyncMock, AsyncMock, AsyncMock],
) -> None:
    """When the worker gives up, unfinished children, parent, and occurrence become terminal failures."""
    parent_repository, job_repository, occurrence_repository, events, snapshot_repository = parent_repositories
    occurrence = _occurrence()
    parent, jobs = _parent_with_jobs(2)
    parent.occurrence_id = occurrence.id
    first, second = jobs
    first.status = ScrapingJobStatus.RETRYABLE_FAILURE
    parent_repository.get.return_value = parent
    job_repository.list_by_parent.return_value = [first, second]
    occurrence_repository.get.return_value = occurrence
    job_use_cases = AsyncMock()

    async def _fail(job_id: object, _command: object) -> object:
        target = first if job_id == first.id else second
        target.status = ScrapingJobStatus.PERMANENT_FAILURE
        return target

    job_use_cases.fail.side_effect = _fail
    use_cases = ParentExecutionUseCases(
        repository=parent_repository,
        scraping_job_repository=job_repository,
        occurrence_repository=occurrence_repository,
        events=events,
        discovery_snapshot_repository=snapshot_repository,
        job_use_cases=job_use_cases,
        clock=lambda: NOW,
    )

    result = await use_cases.fail_execution(parent.id)

    assert job_use_cases.fail.await_count == 2
    assert result.status is ParentExecutionStatus.FAILED
    assert result.failed_count == 2
    assert occurrence.status is ScheduleOccurrenceStatus.FAILED


async def test_fail_execution_marks_discovering_parent_failed(
    parent_repositories: tuple[AsyncMock, AsyncMock, AsyncMock, AsyncMock, AsyncMock],
) -> None:
    """A parent that fails before discovery still becomes failed and closes its occurrence."""
    parent_repository, job_repository, occurrence_repository, events, snapshot_repository = parent_repositories
    occurrence = _occurrence()
    parent = ParentExecution.start(
        trigger_type=TriggerType.SCHEDULED,
        schedule_id=occurrence.schedule_id,
        occurrence_id=occurrence.id,
        gn_identifiers=("GN-001",),
        at=NOW,
    )
    parent_repository.get.return_value = parent
    job_repository.list_by_parent.return_value = []
    occurrence_repository.get.return_value = occurrence
    use_cases = ParentExecutionUseCases(
        repository=parent_repository,
        scraping_job_repository=job_repository,
        occurrence_repository=occurrence_repository,
        events=events,
        discovery_snapshot_repository=snapshot_repository,
        job_use_cases=AsyncMock(),
        clock=lambda: NOW,
    )

    result = await use_cases.fail_execution(parent.id)

    assert result.status is ParentExecutionStatus.FAILED
    assert result.completed_at == NOW
    assert occurrence.status is ScheduleOccurrenceStatus.FAILED
