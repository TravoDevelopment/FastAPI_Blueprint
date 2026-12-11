from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock
from uuid import uuid4

from app.modules.discovery.public import GnDivisionGroupSummary
from app.modules.scraping_jobs.application.ports import GnDivisionGroupProvider, PlaceDiscoveryPort
from app.modules.scraping_jobs.application.use_cases import (
    CreateBulkScrapingSchedulesCommand,
    CreateScrapingScheduleCommand,
    ParentExecutionUseCases,
    ScrapingScheduleUseCases,
    StartParentExecutionCommand,
)
from app.modules.scraping_jobs.domain.entities import DiscoverySnapshotItem
from app.modules.scraping_jobs.domain.value_objects import ScheduleType, TriggerType


async def test_place_schedule_runs_place_discovery_before_facility_snapshot() -> None:
    now = datetime(2026, 12, 11, 10, 0, tzinfo=UTC)
    parent_repo = AsyncMock()
    job_repo = AsyncMock()
    occ_repo = AsyncMock()
    events = AsyncMock()
    events.publish_after_commit = lambda _evts: None
    snapshot_repo = AsyncMock()
    place_discovery = AsyncMock(spec=PlaceDiscoveryPort)
    place_discovery.discover_places.return_value = 2

    snapshot_item = DiscoverySnapshotItem(
        destination_id=uuid4(),
        place_name="Sigiriya",
        latitude=7.957,
        longitude=80.76,
        category_id=uuid4(),
        category_code="PARKING_FACILITIES",
        facility_category_name="Parking",
    )
    snapshot_repo.get_discovery_snapshot.return_value = [snapshot_item]

    use_cases = ParentExecutionUseCases(
        repository=parent_repo,
        scraping_job_repository=job_repo,
        occurrence_repository=occ_repo,
        events=events,
        discovery_snapshot_repository=snapshot_repo,
        place_discovery=place_discovery,
        clock=lambda: now,
    )

    parent = await use_cases.start(
        StartParentExecutionCommand(
            trigger_type=TriggerType.MANUAL,
            schedule_type=ScheduleType.PLACE,
            gn_identifiers=("5233100", "5233110"),
        )
    )
    parent_repo.get.return_value = parent

    jobs = await use_cases.discover_and_create_jobs_from_database(parent_execution_id=parent.id)

    assert [call.args[0] for call in place_discovery.discover_places.await_args_list] == ["5233100", "5233110"]
    snapshot_repo.get_discovery_snapshot.assert_awaited_once_with(gn_identifiers=("5233100", "5233110"))
    assert len(jobs) == 1
    assert jobs[0].place_name == "Sigiriya"


async def test_facility_schedule_skips_place_discovery() -> None:
    now = datetime(2026, 12, 11, 10, 0, tzinfo=UTC)
    parent_repo = AsyncMock()
    job_repo = AsyncMock()
    occ_repo = AsyncMock()
    events = AsyncMock()
    events.publish_after_commit = lambda _evts: None
    snapshot_repo = AsyncMock()
    snapshot_repo.get_discovery_snapshot.return_value = []
    place_discovery = AsyncMock(spec=PlaceDiscoveryPort)

    use_cases = ParentExecutionUseCases(
        repository=parent_repo,
        scraping_job_repository=job_repo,
        occurrence_repository=occ_repo,
        events=events,
        discovery_snapshot_repository=snapshot_repo,
        place_discovery=place_discovery,
        clock=lambda: now,
    )

    parent = await use_cases.start(
        StartParentExecutionCommand(
            trigger_type=TriggerType.MANUAL,
            schedule_type=ScheduleType.FACILITY,
            gn_identifiers=("5233100",),
        )
    )
    parent_repo.get.return_value = parent

    await use_cases.discover_and_create_jobs_from_database(parent_execution_id=parent.id)

    place_discovery.discover_places.assert_not_awaited()
    snapshot_repo.get_discovery_snapshot.assert_awaited_once_with(gn_identifiers=("5233100",))


async def test_create_schedule_preserves_schedule_type() -> None:
    now = datetime(2026, 12, 11, 10, 0, tzinfo=UTC)
    schedule_repo = AsyncMock()
    occ_repo = AsyncMock()
    use_cases = ScrapingScheduleUseCases(repository=schedule_repo, occurrence_repository=occ_repo, clock=lambda: now)

    schedule = await use_cases.create(
        CreateScrapingScheduleCommand(
            name="Group 001 Place Discovery",
            next_run_at=now,
            schedule_type=ScheduleType.PLACE,
            gn_identifiers=("5233100",),
        )
    )

    assert schedule.schedule_type is ScheduleType.PLACE
    schedule_repo.add.assert_awaited_once_with(schedule)


async def test_create_bulk_schedules_staggers_next_run_across_week() -> None:
    start = datetime(2026, 12, 14, 2, 0, tzinfo=UTC)
    schedule_repo = AsyncMock()
    occ_repo = AsyncMock()
    group_provider = AsyncMock(spec=GnDivisionGroupProvider)
    group_provider.list_groups.return_value = [
        GnDivisionGroupSummary(
            group_index=1,
            group_name="Group 001",
            division_count=2,
            gn_identifiers=("5233100", "5233110"),
            sample_names=("A", "B"),
        ),
        GnDivisionGroupSummary(
            group_index=2,
            group_name="Group 002",
            division_count=2,
            gn_identifiers=("5233120", "5233130"),
            sample_names=("C", "D"),
        ),
    ]

    use_cases = ScrapingScheduleUseCases(
        repository=schedule_repo,
        occurrence_repository=occ_repo,
        gn_group_provider=group_provider,
        clock=lambda: start,
    )

    created = await use_cases.create_bulk_for_groups(
        CreateBulkScrapingSchedulesCommand(
            next_run_at=start,
            schedule_type=ScheduleType.PLACE,
            interval_days=7,
        )
    )

    assert len(created) == 2
    assert created[0].name.value == "Place Discovery - Group 001"
    assert created[1].name.value == "Place Discovery - Group 002"
    assert created[0].next_run_at == start
    assert created[1].next_run_at == start + timedelta(minutes=(7 * 24 * 60) // 2)
    assert created[0].next_run_at != created[1].next_run_at
    assert schedule_repo.add.await_count == 2
