"""Use-case tests for the read-only scraping-job query endpoints."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.modules.scraping_jobs.application.ports import (
    JobAttemptRepository,
    ParentExecutionRepository,
    ScheduleOccurrenceRepository,
    ScrapingJobRepository,
    ScrapingScheduleRepository,
)
from app.modules.scraping_jobs.application.use_cases import (
    ParentExecutionUseCases,
    ScrapingJobUseCases,
    ScrapingScheduleUseCases,
)
from app.modules.scraping_jobs.domain.entities import (
    JobAttempt,
    ParentExecution,
    ScheduleOccurrence,
    ScrapingJob,
    ScrapingSchedule,
)
from app.modules.scraping_jobs.domain.value_objects import (
    JobAttemptPhase,
    JobSequence,
    OccurrenceKey,
    ParentExecutionStatus,
    ScheduleFrequency,
    ScheduleName,
    TriggerType,
)

NOW = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)
DUE_AT = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)


@pytest.fixture(scope="function")  # noqa: PT003
def schedule_repositories() -> tuple[AsyncMock, AsyncMock]:
    """Provide isolated async doubles for schedule and occurrence persistence."""
    return AsyncMock(spec=ScrapingScheduleRepository), AsyncMock(spec=ScheduleOccurrenceRepository)


def _schedule() -> ScrapingSchedule:
    return ScrapingSchedule(
        id=uuid4(),
        name=ScheduleName("Weekly scrape"),
        frequency=ScheduleFrequency.WEEKLY,
        interval_days=7,
        next_run_at=DUE_AT,
        is_enabled=True,
    )


async def test_list_and_get_scraping_schedules(
    schedule_repositories: tuple[AsyncMock, AsyncMock],
) -> None:
    """Schedule reads delegate to the schedule repository unchanged."""
    schedule_repository, occurrence_repository = schedule_repositories
    schedule = _schedule()
    schedule_repository.list_all.return_value = [schedule]
    schedule_repository.get.return_value = schedule
    use_cases = ScrapingScheduleUseCases(
        repository=schedule_repository,
        occurrence_repository=occurrence_repository,
        clock=lambda: NOW,
    )

    assert await use_cases.list_all() == [schedule]
    assert await use_cases.get(schedule.id) is schedule
    schedule_repository.get.assert_awaited_once_with(schedule.id)


async def test_list_and_get_schedule_occurrences(
    schedule_repositories: tuple[AsyncMock, AsyncMock],
) -> None:
    """Occurrence reads delegate to the occurrence repository unchanged."""
    schedule_repository, occurrence_repository = schedule_repositories
    occurrence = ScheduleOccurrence(
        id=uuid4(),
        schedule_id=uuid4(),
        occurrence_key=OccurrenceKey(DUE_AT.isoformat()),
        due_at=DUE_AT,
    )
    occurrence_repository.list_all.return_value = [occurrence]
    occurrence_repository.get.return_value = occurrence
    use_cases = ScrapingScheduleUseCases(
        repository=schedule_repository,
        occurrence_repository=occurrence_repository,
        clock=lambda: NOW,
    )

    assert await use_cases.list_occurrences() == [occurrence]
    assert await use_cases.get_occurrence(occurrence.id) is occurrence
    occurrence_repository.get.assert_awaited_once_with(occurrence.id)


async def test_list_and_get_parent_executions() -> None:
    """Parent execution reads delegate to the parent repository unchanged."""
    repository = AsyncMock(spec=ParentExecutionRepository)
    parent = ParentExecution(
        id=uuid4(),
        trigger_type=TriggerType.MANUAL,
        status=ParentExecutionStatus.DISCOVERING,
    )
    repository.list_all.return_value = [parent]
    repository.get.return_value = parent
    use_cases = ParentExecutionUseCases(
        repository=repository,
        scraping_job_repository=AsyncMock(spec=ScrapingJobRepository),
        occurrence_repository=AsyncMock(spec=ScheduleOccurrenceRepository),
        events=AsyncMock(),
        discovery_snapshot_repository=AsyncMock(),
        clock=lambda: NOW,
    )

    assert await use_cases.list_all() == [parent]
    assert await use_cases.get(parent.id) is parent
    repository.get.assert_awaited_once_with(parent.id)


async def test_list_attempts_confirms_job_then_returns_attempts() -> None:
    """Attempt reads fail on an unknown job and otherwise return its attempts."""
    repository = AsyncMock(spec=ScrapingJobRepository)
    attempt_repository = AsyncMock(spec=JobAttemptRepository)
    job = ScrapingJob(
        id=uuid4(),
        parent_execution_id=uuid4(),
        sequence=JobSequence(1),
        destination_id=uuid4(),
        place_name="Central Cafe",
    )
    attempt = JobAttempt(
        id=uuid4(),
        scraping_job_id=job.id,
        phase=JobAttemptPhase.SCRAPER,
        attempt_number=1,
    )
    repository.get.return_value = job
    attempt_repository.list_by_job.return_value = [attempt]
    use_cases = ScrapingJobUseCases(
        repository=repository,
        attempt_repository=attempt_repository,
        events=AsyncMock(),
        clock=lambda: NOW,
    )

    assert await use_cases.list_attempts(job.id) == [attempt]
    repository.get.assert_awaited_once_with(job.id)
    attempt_repository.list_by_job.assert_awaited_once_with(job.id)
