"""Use-case tests for parent-execution discovery snapshot creation."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from app.modules.scraping_jobs.application.ports import (
    DiscoverySnapshotRepository,
    ParentExecutionRepository,
    ScheduleOccurrenceRepository,
    ScrapingJobRepository,
)
from app.modules.scraping_jobs.application.use_cases import ParentExecutionUseCases
from app.modules.scraping_jobs.domain.entities import DiscoverySnapshotItem, ParentExecution
from app.modules.scraping_jobs.domain.value_objects import ParentExecutionStatus, TriggerType
from app.modules.scraping_jobs.infrastructure.persistence.sqlalchemy_discovery_snapshot_repository import (
    SqlAlchemyDiscoverySnapshotRepository,
)
from app.modules.source_registry.public import FacilityCategorySnapshotRecord

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)


@pytest.fixture(scope="function")  # noqa: PT003
def repositories() -> tuple[AsyncMock, AsyncMock, AsyncMock, AsyncMock, AsyncMock]:
    """Provide isolated async doubles for parent execution use cases."""
    return (
        AsyncMock(spec=ParentExecutionRepository),
        AsyncMock(spec=ScrapingJobRepository),
        AsyncMock(spec=ScheduleOccurrenceRepository),
        AsyncMock(),
        AsyncMock(spec=DiscoverySnapshotRepository),
    )


async def test_discover_and_create_jobs_from_database_cross_product(
    repositories: tuple[AsyncMock, AsyncMock, AsyncMock, AsyncMock, AsyncMock],
) -> None:
    """Every destination x every active facility category becomes one queued job."""
    parent_repository, job_repository, occurrence_repository, events, snapshot_repository = repositories
    parent = ParentExecution.start(trigger_type=TriggerType.MANUAL, gn_identifiers=("GN-001",), at=NOW)
    parent_repository.get.return_value = parent

    sigiriya_id = uuid4()
    kandy_id = uuid4()
    hotel_id = uuid4()
    food_id = uuid4()
    snapshot_repository.get_discovery_snapshot.return_value = [
        DiscoverySnapshotItem(
            destination_id=sigiriya_id,
            place_name="Sigiriya",
            latitude=7.957,
            longitude=80.7603,
            category_id=hotel_id,
            category_code="ACCOMMODATION_FACILITIES",
            facility_category_name="Hotel",
        ),
        DiscoverySnapshotItem(
            destination_id=sigiriya_id,
            place_name="Sigiriya",
            latitude=7.957,
            longitude=80.7603,
            category_id=food_id,
            category_code="FOOD_BEVERAGE_FACILITIES",
            facility_category_name="Food",
        ),
        DiscoverySnapshotItem(
            destination_id=kandy_id,
            place_name="Kandy",
            latitude=7.2906,
            longitude=80.6337,
            category_id=hotel_id,
            category_code="ACCOMMODATION_FACILITIES",
            facility_category_name="Hotel",
        ),
        DiscoverySnapshotItem(
            destination_id=kandy_id,
            place_name="Kandy",
            latitude=7.2906,
            longitude=80.6337,
            category_id=food_id,
            category_code="FOOD_BEVERAGE_FACILITIES",
            facility_category_name="Food",
        ),
    ]

    use_cases = ParentExecutionUseCases(
        repository=parent_repository,
        scraping_job_repository=job_repository,
        occurrence_repository=occurrence_repository,
        events=events,
        discovery_snapshot_repository=snapshot_repository,
        clock=lambda: NOW,
    )

    jobs = await use_cases.discover_and_create_jobs_from_database(parent_execution_id=parent.id)

    assert len(jobs) == 4
    assert {(job.place_name, job.facility_category_name) for job in jobs} == {
        ("Sigiriya", "Hotel"),
        ("Sigiriya", "Food"),
        ("Kandy", "Hotel"),
        ("Kandy", "Food"),
    }
    assert all(job.destination_id in {sigiriya_id, kandy_id} for job in jobs)
    assert [job.sequence.value for job in jobs] == [1, 2, 3, 4]
    assert parent.discovery_completed is True
    assert parent.total_count == 4
    job_repository.add_many.assert_awaited_once()


async def test_discover_and_create_jobs_from_database_empty_snapshot(
    repositories: tuple[AsyncMock, AsyncMock, AsyncMock, AsyncMock, AsyncMock],
) -> None:
    """An empty snapshot creates no jobs but still completes discovery."""
    parent_repository, job_repository, occurrence_repository, events, snapshot_repository = repositories
    parent = ParentExecution.start(trigger_type=TriggerType.MANUAL, gn_identifiers=("GN-001",), at=NOW)
    parent_repository.get.return_value = parent
    snapshot_repository.get_discovery_snapshot.return_value = []

    use_cases = ParentExecutionUseCases(
        repository=parent_repository,
        scraping_job_repository=job_repository,
        occurrence_repository=occurrence_repository,
        events=events,
        discovery_snapshot_repository=snapshot_repository,
        clock=lambda: NOW,
    )

    jobs = await use_cases.discover_and_create_jobs_from_database(parent_execution_id=parent.id)

    assert jobs == []
    assert parent.discovery_completed is True
    assert parent.total_count == 0


async def test_reconcile_summary_with_no_children_succeeds(
    repositories: tuple[AsyncMock, AsyncMock, AsyncMock, AsyncMock, AsyncMock],
) -> None:
    parent_repository, job_repository, occurrence_repository, events, snapshot_repository = repositories
    parent = ParentExecution.start(trigger_type=TriggerType.MANUAL, gn_identifiers=("GN-001",), at=NOW)
    parent.discovery_completed = True
    parent_repository.get.return_value = parent
    job_repository.list_by_parent.return_value = []
    use_cases = ParentExecutionUseCases(
        repository=parent_repository,
        scraping_job_repository=job_repository,
        occurrence_repository=occurrence_repository,
        events=events,
        discovery_snapshot_repository=snapshot_repository,
        clock=lambda: NOW,
    )

    result = await use_cases.reconcile_summary(parent_execution_id=parent.id)

    assert result.status is ParentExecutionStatus.SUCCEEDED
    assert result.total_count == 0


async def test_discovery_snapshot_adapter_maps_source_registry_records() -> None:
    destination_id = uuid4()
    category_id = uuid4()
    source_registry = AsyncMock()
    source_registry.list_facility_category_snapshot.return_value = [
        FacilityCategorySnapshotRecord(
            destination_id=destination_id,
            destination_name="Sigiriya",
            latitude=7.957,
            longitude=80.7603,
            facility_category_id=category_id,
            facility_category_name="Hotel",
            category_code="ACCOMMODATION_FACILITIES",
        )
    ]
    adapter = SqlAlchemyDiscoverySnapshotRepository(source_registry)

    snapshot = await adapter.get_discovery_snapshot()

    assert snapshot == [
        DiscoverySnapshotItem(
            destination_id=destination_id,
            place_name="Sigiriya",
            latitude=7.957,
            longitude=80.7603,
            category_id=category_id,
            category_code="ACCOMMODATION_FACILITIES",
            facility_category_name="Hotel",
        )
    ]
