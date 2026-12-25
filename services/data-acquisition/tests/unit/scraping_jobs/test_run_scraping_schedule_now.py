"""Use-case tests for the administrator-only async Run Now action."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

from app.modules.scraping_jobs.application.ports import (
    EventPublisher,
    ParentExecutionQueue,
    ParentExecutionRepository,
    ScrapingScheduleRepository,
)
from app.modules.scraping_jobs.application.use_cases import RunScrapingScheduleNow
from app.modules.scraping_jobs.domain.entities import ScrapingSchedule
from app.modules.scraping_jobs.domain.exceptions import (
    InvalidScrapingScheduleState,
    ScrapingScheduleNotFound,
)
from app.modules.scraping_jobs.domain.value_objects import (
    ParentExecutionStatus,
    ScheduleFrequency,
    ScheduleName,
    TriggerType,
)

NOW = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)
NEXT_RUN_AT = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)


@pytest.fixture(scope="function")  # noqa: PT003
def collaborators() -> tuple[AsyncMock, AsyncMock, MagicMock, MagicMock]:
    """Provide isolated doubles for schedule, parent persistence, events and queue."""
    return (
        AsyncMock(spec=ScrapingScheduleRepository),
        AsyncMock(spec=ParentExecutionRepository),
        MagicMock(spec=EventPublisher),
        MagicMock(spec=ParentExecutionQueue),
    )


def _schedule(*, is_enabled: bool, is_deleted: bool = False) -> ScrapingSchedule:
    return ScrapingSchedule(
        id=uuid4(),
        name=ScheduleName("Weekly scrape"),
        frequency=ScheduleFrequency.WEEKLY,
        interval_days=7,
        next_run_at=NEXT_RUN_AT,
        gn_identifiers=("GN-001",),
        is_enabled=is_enabled,
        is_deleted=is_deleted,
    )


async def test_run_now_queues_a_disabled_schedule(
    collaborators: tuple[AsyncMock, AsyncMock, MagicMock, MagicMock],
) -> None:
    """An admin may run a disabled schedule: it gets a manual parent queued after commit."""
    schedule_repository, parent_repository, events, queue = collaborators
    schedule = _schedule(is_enabled=False)
    schedule_repository.get.return_value = schedule
    use_case = RunScrapingScheduleNow(
        repository=schedule_repository,
        parent_execution_repository=parent_repository,
        events=events,
        queue=queue,
        clock=lambda: NOW,
    )

    parent = await use_case.run(schedule.id)

    assert parent.trigger_type is TriggerType.MANUAL
    assert parent.schedule_id == schedule.id
    assert parent.occurrence_id is None
    assert parent.status is ParentExecutionStatus.DISCOVERING
    parent_repository.add.assert_awaited_once_with(parent)
    events.publish_after_commit.assert_called_once()
    queue.enqueue_after_commit.assert_called_once_with(parent.id)


async def test_run_now_rejects_a_deleted_schedule(
    collaborators: tuple[AsyncMock, AsyncMock, MagicMock, MagicMock],
) -> None:
    """A soft-deleted schedule cannot be run and nothing is persisted or queued."""
    schedule_repository, parent_repository, events, queue = collaborators
    schedule_repository.get.return_value = _schedule(is_enabled=True, is_deleted=True)
    use_case = RunScrapingScheduleNow(
        repository=schedule_repository,
        parent_execution_repository=parent_repository,
        events=events,
        queue=queue,
        clock=lambda: NOW,
    )

    with pytest.raises(InvalidScrapingScheduleState):
        await use_case.run(uuid4())

    parent_repository.add.assert_not_awaited()
    events.publish_after_commit.assert_not_called()
    queue.enqueue_after_commit.assert_not_called()


async def test_run_now_propagates_missing_schedule(
    collaborators: tuple[AsyncMock, AsyncMock, MagicMock, MagicMock],
) -> None:
    """An unknown schedule surfaces the repository's not-found error."""
    schedule_repository, parent_repository, events, queue = collaborators
    schedule_repository.get.side_effect = ScrapingScheduleNotFound()
    use_case = RunScrapingScheduleNow(
        repository=schedule_repository,
        parent_execution_repository=parent_repository,
        events=events,
        queue=queue,
        clock=lambda: NOW,
    )

    with pytest.raises(ScrapingScheduleNotFound):
        await use_case.run(uuid4())

    parent_repository.add.assert_not_awaited()
    queue.enqueue_after_commit.assert_not_called()
