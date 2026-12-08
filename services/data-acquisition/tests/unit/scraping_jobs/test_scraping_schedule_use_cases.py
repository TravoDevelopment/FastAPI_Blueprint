"""Use-case tests for scraping schedule occurrences."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.modules.scraping_jobs.application.ports import ScheduleOccurrenceRepository, ScrapingScheduleRepository
from app.modules.scraping_jobs.application.use_cases import ScrapingScheduleUseCases
from app.modules.scraping_jobs.domain.entities import ScrapingSchedule
from app.modules.scraping_jobs.domain.events import ScheduleOccurrenceCreated
from app.modules.scraping_jobs.domain.value_objects import ScheduleFrequency, ScheduleName

NOW = datetime(2026, 12, 4, 12, 0, tzinfo=UTC)
DUE_AT = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)


@pytest.fixture(scope="function")  # noqa: PT003
def repositories() -> tuple[AsyncMock, AsyncMock]:
    """Provide isolated async repository doubles for schedule-occurrence creation."""
    return AsyncMock(spec=ScrapingScheduleRepository), AsyncMock(spec=ScheduleOccurrenceRepository)


async def test_create_occurrence_persists_pending_occurrence_for_next_run(
    repositories: tuple[AsyncMock, AsyncMock],
) -> None:
    """Derive the occurrence key and due time from the schedule and persist the new occurrence."""
    schedule_repository, occurrence_repository = repositories
    schedule = ScrapingSchedule(
        id=uuid4(),
        name=ScheduleName("Weekly scrape"),
        frequency=ScheduleFrequency.WEEKLY,
        interval_days=7,
        next_run_at=DUE_AT,
        is_enabled=True,
    )
    schedule_repository.get.return_value = schedule
    use_cases = ScrapingScheduleUseCases(
        repository=schedule_repository,
        occurrence_repository=occurrence_repository,
        clock=lambda: NOW,
    )

    occurrence = await use_cases.create_occurrence(schedule.id)

    assert occurrence.schedule_id == schedule.id
    assert occurrence.occurrence_key.value == DUE_AT.isoformat()
    assert occurrence.due_at == DUE_AT
    assert occurrence.created_at == NOW
    assert occurrence.status.value == "pending"
    event = occurrence.pull_events()[0]
    assert isinstance(event, ScheduleOccurrenceCreated)
    assert event.occurrence_key == DUE_AT.isoformat()
    occurrence_repository.add.assert_awaited_once_with(occurrence)
