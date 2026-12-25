"""Use-case tests for scraping schedule occurrences."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.modules.scraping_jobs.application.ports import ScheduleOccurrenceRepository, ScrapingScheduleRepository
from app.modules.scraping_jobs.application.use_cases import (
    CreateScrapingScheduleCommand,
    ScrapingScheduleUseCases,
)
from app.modules.scraping_jobs.domain.entities import ScrapingSchedule
from app.modules.scraping_jobs.domain.events import ScheduleOccurrenceCreated, ScrapingScheduleCreated
from app.modules.scraping_jobs.domain.exceptions import (
    InvalidGnIdentifiers,
    InvalidScheduleInterval,
    InvalidScrapingScheduleState,
)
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


async def test_create_accepts_custom_interval_days(repositories: tuple[AsyncMock, AsyncMock]) -> None:
    """A schedule may run every N days between 1 and 365, not only weekly."""
    schedule_repository, _ = repositories
    use_cases = ScrapingScheduleUseCases(
        repository=schedule_repository,
        occurrence_repository=repositories[1],
        clock=lambda: NOW,
    )

    schedule = await use_cases.create(
        CreateScrapingScheduleCommand(
            name="Every three days",
            next_run_at=DUE_AT,
            interval_days=3,
            gn_identifiers=("GN-001",),
        )
    )

    assert schedule.interval_days == 3
    assert schedule.next_run_at == DUE_AT
    event = schedule.pull_events()[0]
    assert isinstance(event, ScrapingScheduleCreated)
    assert event.interval_days == 3
    schedule_repository.add.assert_awaited_once_with(schedule)


@pytest.mark.parametrize("interval_days", [0, -1, 366])
async def test_create_rejects_interval_outside_supported_range(
    repositories: tuple[AsyncMock, AsyncMock],
    interval_days: int,
) -> None:
    """Intervals must stay within 1-365 days."""
    use_cases = ScrapingScheduleUseCases(
        repository=repositories[0],
        occurrence_repository=repositories[1],
        clock=lambda: NOW,
    )

    with pytest.raises(InvalidScheduleInterval):
        await use_cases.create(
            CreateScrapingScheduleCommand(
                name="Out of range",
                next_run_at=DUE_AT,
                interval_days=interval_days,
                gn_identifiers=("GN-001",),
            )
        )

    repositories[0].add.assert_not_awaited()


async def test_enable_disable_and_delete_schedule(repositories: tuple[AsyncMock, AsyncMock]) -> None:
    """Schedules transition cleanly between disabled, enabled, and soft-deleted states."""
    schedule_repository, occurrence_repository = repositories
    schedule = ScrapingSchedule(
        id=uuid4(),
        name=ScheduleName("Lifecycle schedule"),
        frequency=ScheduleFrequency.WEEKLY,
        interval_days=7,
        next_run_at=DUE_AT,
        gn_identifiers=("GN-001",),
        is_enabled=False,
    )
    schedule_repository.get.return_value = schedule
    use_cases = ScrapingScheduleUseCases(
        repository=schedule_repository,
        occurrence_repository=occurrence_repository,
        clock=lambda: NOW,
    )

    enabled = await use_cases.enable(schedule.id)
    assert enabled.is_enabled is True
    assert enabled.updated_at == NOW

    disabled = await use_cases.disable(schedule.id)
    assert disabled.is_enabled is False

    deleted = await use_cases.delete(schedule.id)
    assert deleted.is_deleted is True
    assert deleted.is_enabled is False
    assert schedule_repository.update.await_count == 3


async def test_deleted_schedule_rejects_enable_and_second_delete(
    repositories: tuple[AsyncMock, AsyncMock],
) -> None:
    """Deleted schedules cannot be re-enabled or deleted twice."""
    schedule_repository, occurrence_repository = repositories
    schedule = ScrapingSchedule(
        id=uuid4(),
        name=ScheduleName("Deleted schedule"),
        frequency=ScheduleFrequency.WEEKLY,
        interval_days=7,
        next_run_at=DUE_AT,
        gn_identifiers=("GN-001",),
        is_enabled=False,
        is_deleted=True,
    )
    schedule_repository.get.return_value = schedule
    use_cases = ScrapingScheduleUseCases(
        repository=schedule_repository,
        occurrence_repository=occurrence_repository,
        clock=lambda: NOW,
    )

    with pytest.raises(InvalidScrapingScheduleState):
        await use_cases.enable(schedule.id)
    with pytest.raises(InvalidScrapingScheduleState):
        await use_cases.delete(schedule.id)
    schedule_repository.update.assert_not_awaited()


async def test_create_rejects_empty_gn_identifiers(repositories: tuple[AsyncMock, AsyncMock]) -> None:
    """At least one GN division identifier is required when creating a schedule."""
    use_cases = ScrapingScheduleUseCases(
        repository=repositories[0],
        occurrence_repository=repositories[1],
        clock=lambda: NOW,
    )

    with pytest.raises(InvalidGnIdentifiers):
        await use_cases.create(
            CreateScrapingScheduleCommand(
                name="Missing GN",
                next_run_at=DUE_AT,
                interval_days=7,
                gn_identifiers=(),
            )
        )

    repositories[0].add.assert_not_awaited()
