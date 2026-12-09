"""Sequential child-job execution rules for one parent execution."""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.modules.scraping_jobs.application.ports import JobAttemptRepository, ScrapingJobRepository
from app.modules.scraping_jobs.application.use_cases import ScrapingJobUseCases
from app.modules.scraping_jobs.domain.entities import DiscoverySnapshotItem, ParentExecution, ScrapingJob
from app.modules.scraping_jobs.domain.exceptions import PreviousJobNotFinished
from app.modules.scraping_jobs.domain.value_objects import ScrapingJobStatus, TriggerType

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)


def _parent_with_two_jobs() -> tuple[ScrapingJob, ScrapingJob]:
    parent = ParentExecution.start(trigger_type=TriggerType.MANUAL, gn_identifiers=("GN-001",), at=NOW)
    snapshot = [
        DiscoverySnapshotItem(
            destination_id=uuid4(),
            place_name="First place",
            latitude=7.29,
            longitude=80.63,
            category_id=uuid4(),
            category_code="ACCOMMODATION_FACILITIES",
            facility_category_name="First category",
        ),
        DiscoverySnapshotItem(
            destination_id=uuid4(),
            place_name="Second place",
            latitude=7.29,
            longitude=80.63,
            category_id=uuid4(),
            category_code="FOOD_BEVERAGE_FACILITIES",
            facility_category_name="Second category",
        ),
    ]
    jobs = parent.create_child_jobs(discovery_snapshot=snapshot, at=NOW)
    return jobs[0], jobs[1]


def _use_cases(repository: AsyncMock) -> ScrapingJobUseCases:
    return ScrapingJobUseCases(
        repository=repository,
        attempt_repository=AsyncMock(spec=JobAttemptRepository),
        events=AsyncMock(),
        clock=lambda: NOW,
    )


async def test_discovery_assigns_stable_sequence_in_snapshot_order() -> None:
    first, second = _parent_with_two_jobs()

    assert [first.sequence.value, second.sequence.value] == [1, 2]
    assert first.place_name == "First place"
    assert second.place_name == "Second place"


async def test_second_job_cannot_begin_while_first_is_queued() -> None:
    first, second = _parent_with_two_jobs()
    repository = AsyncMock(spec=ScrapingJobRepository)
    repository.get.side_effect = [second, first]
    repository.list_previous_by_parent.return_value = [first]

    with pytest.raises(PreviousJobNotFinished):
        await _use_cases(repository).begin_scraping(second.id)

    repository.list_previous_by_parent.assert_awaited_once_with(second.parent_execution_id, sequence=2)
    repository.update.assert_not_awaited()


async def test_second_job_can_begin_after_first_succeeds() -> None:
    first, second = _parent_with_two_jobs()
    first.status = ScrapingJobStatus.SUCCEEDED
    repository = AsyncMock(spec=ScrapingJobRepository)
    repository.get.return_value = second
    repository.list_previous_by_parent.return_value = [first]

    started = await _use_cases(repository).begin_scraping(second.id)

    assert started.status is ScrapingJobStatus.SCRAPING
    repository.update.assert_awaited_once_with(second)


async def test_retryable_failure_blocks_next_job() -> None:
    first, second = _parent_with_two_jobs()
    first.status = ScrapingJobStatus.RETRYABLE_FAILURE
    repository = AsyncMock(spec=ScrapingJobRepository)
    repository.get.return_value = second
    repository.list_previous_by_parent.return_value = [first]

    with pytest.raises(PreviousJobNotFinished):
        await _use_cases(repository).begin_scraping(second.id)


async def test_cancelled_or_permanently_failed_previous_job_allows_next_job() -> None:
    for terminal_status in (ScrapingJobStatus.CANCELLED, ScrapingJobStatus.PERMANENT_FAILURE):
        first, second = _parent_with_two_jobs()
        first.status = terminal_status
        repository = AsyncMock(spec=ScrapingJobRepository)
        repository.get.return_value = second
        repository.list_previous_by_parent.return_value = [first]

        started = await _use_cases(repository).begin_scraping(second.id)

        assert started.status is ScrapingJobStatus.SCRAPING


async def test_first_job_has_no_previous_jobs() -> None:
    first, _second = _parent_with_two_jobs()
    repository = AsyncMock(spec=ScrapingJobRepository)
    repository.get.return_value = first
    repository.list_previous_by_parent.return_value = []

    started = await _use_cases(repository).begin_scraping(first.id)

    assert started.status is ScrapingJobStatus.SCRAPING
    assert started.updated_at == NOW


async def test_terminal_predecessor_is_not_retry_due() -> None:
    first, _second = _parent_with_two_jobs()
    first.status = ScrapingJobStatus.PERMANENT_FAILURE

    assert not first.is_retry_due(next_retry_at=NOW - timedelta(seconds=1), at=NOW)
