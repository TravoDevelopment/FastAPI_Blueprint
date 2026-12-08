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
from app.modules.scraping_jobs.domain.entities import ParentExecution, ScheduleOccurrence, ScrapingSchedule
from app.modules.scraping_jobs.domain.value_objects import (
    OccurrenceKey,
    ParentExecutionStatus,
    ScheduleFrequency,
    ScheduleName,
    ScheduleOccurrenceStatus,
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


async def test_claim_due_occurrences_claims_and_starts_processing(
    parent_repositories: tuple[AsyncMock, AsyncMock, AsyncMock, AsyncMock, AsyncMock],
) -> None:
    """A due pending occurrence is claimed by a scheduled parent and starts processing."""
    parent_repository, job_repository, occurrence_repository, events, snapshot_repository = parent_repositories
    schedule_id = uuid4()
    occurrence = ScheduleOccurrence(
        id=uuid4(),
        schedule_id=schedule_id,
        occurrence_key=OccurrenceKey(DUE_AT.isoformat()),
        due_at=DUE_AT,
    )
    occurrence_repository.list_due.return_value = [occurrence]
    use_cases = ParentExecutionUseCases(
        repository=parent_repository,
        scraping_job_repository=job_repository,
        occurrence_repository=occurrence_repository,
        events=events,
        discovery_snapshot_repository=snapshot_repository,
        clock=lambda: NOW,
    )

    parents = await use_cases.claim_due_occurrences()

    assert len(parents) == 1
    assert parents[0].trigger_type is TriggerType.SCHEDULED
    assert parents[0].schedule_id == schedule_id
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
