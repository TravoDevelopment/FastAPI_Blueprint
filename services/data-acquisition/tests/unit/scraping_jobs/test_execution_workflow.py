"""End-to-end execution workflow tests for sequential child jobs."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError, OperationalError, ProgrammingError

from app.modules.discovery.public import (
    Coordinates as DiscoveryCoordinates,
)
from app.modules.discovery.public import (
    DiscoverFacilitiesCommand,
    DiscoveryProviderUnavailable,
    FacilityCandidate,
    InvalidCategoryCode,
    InvalidSearchRadius,
    NearbyFacility,
)
from app.modules.scraping_jobs.application.ports import (
    FacilityConstraintViolation,
    FacilityDiscoveryPort,
    FacilityPersistencePort,
    JobAttemptRepository,
    ParentExecutionRepository,
    ScrapingJobRepository,
    TransientFacilityPersistenceError,
)
from app.modules.scraping_jobs.application.use_cases import ParentExecutionUseCases, ScrapingJobUseCases
from app.modules.scraping_jobs.domain.entities import DiscoverySnapshotItem, JobAttempt, ParentExecution, ScrapingJob
from app.modules.scraping_jobs.domain.value_objects import (
    JobAttemptPhase,
    JobAttemptStatus,
    ParentExecutionStatus,
    RetryPolicy,
    ScrapingJobStatus,
    TriggerType,
)
from app.modules.scraping_jobs.infrastructure.facility_discovery_adapter import DiscoveryFacilityDiscoveryAdapter
from app.modules.scraping_jobs.infrastructure.facility_persistence_adapter import (
    SourceRegistryFacilityPersistenceAdapter,
)
from app.modules.source_registry.public import InvalidCategoryAssignment

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)


def _job(place_name: str = "Kandy") -> ScrapingJob:
    parent = ParentExecution.start(trigger_type=TriggerType.MANUAL, gn_identifiers=("GN-001",), at=NOW)
    snapshot = [
        DiscoverySnapshotItem(
            destination_id=uuid4(),
            place_name=place_name,
            latitude=7.2906,
            longitude=80.6337,
            category_id=uuid4(),
            category_code="ACCOMMODATION_FACILITIES",
            facility_category_name="Accommodation",
        )
    ]
    return parent.create_child_jobs(discovery_snapshot=snapshot, at=NOW)[0]


def _nearby(name: str = "Lake View Hotel") -> NearbyFacility:
    return NearbyFacility(
        facility=FacilityCandidate(
            name=name,
            coordinates=DiscoveryCoordinates(latitude=7.292, longitude=80.635),
            category_codes=("ACCOMMODATION_FACILITIES",),
            details="Hotel by the lake",
            source_urls=("https://example.com/lake-view-hotel",),
        ),
        distance_meters=500.0,
    )


class _Harness:
    """In-memory attempt store plus repository doubles for one job execution."""

    def __init__(self, job: ScrapingJob) -> None:
        self.job = job
        self.attempts: list[JobAttempt] = []
        self.repository = AsyncMock(spec=ScrapingJobRepository)
        self.repository.get.return_value = job
        self.repository.list_previous_by_parent.return_value = []
        self.attempt_repository = AsyncMock(spec=JobAttemptRepository)
        self.attempt_repository.list_by_job.side_effect = lambda _job_id: list(self.attempts)

        async def _add(attempt: JobAttempt) -> None:
            self.attempts.append(attempt)

        self.attempt_repository.add.side_effect = _add
        self.discovery = AsyncMock(spec=FacilityDiscoveryPort)
        self.discovery.discover_facilities.return_value = [_nearby()]
        self.persistence = AsyncMock(spec=FacilityPersistencePort)
        self.persistence.persist_facilities.return_value = 1
        self.events = MagicMock()

    def use_cases(self) -> ScrapingJobUseCases:
        return ScrapingJobUseCases(
            repository=self.repository,
            attempt_repository=self.attempt_repository,
            events=self.events,
            discovery=self.discovery,
            persistence=self.persistence,
            clock=lambda: NOW,
        )


async def test_execute_discovers_persists_and_succeeds_job() -> None:
    job = _job()
    harness = _Harness(job)

    result = await harness.use_cases().execute(job.id)

    assert result.status is ScrapingJobStatus.SUCCEEDED
    assert result.result_reference == "facilities:1"
    harness.discovery.discover_facilities.assert_awaited_once_with(job)
    harness.persistence.persist_facilities.assert_awaited_once_with(
        job, harness.discovery.discover_facilities.return_value
    )
    assert len(harness.attempts) == 1
    assert harness.attempts[0].status is JobAttemptStatus.SUCCEEDED
    assert harness.attempts[0].finished_at == NOW


async def test_execute_discovery_unavailable_is_retryable_and_blocks() -> None:
    job = _job()
    harness = _Harness(job)
    harness.discovery.discover_facilities.side_effect = DiscoveryProviderUnavailable("down")

    result = await harness.use_cases().execute(job.id)

    assert result.status is ScrapingJobStatus.RETRYABLE_FAILURE
    harness.persistence.persist_facilities.assert_not_awaited()
    assert harness.attempts[0].status is JobAttemptStatus.RETRYABLE_FAILURE
    assert harness.attempts[0].error_code == "discovery_provider_unavailable"
    assert harness.attempts[0].next_retry_at is not None


async def test_execute_zero_facilities_succeeds() -> None:
    job = _job()
    harness = _Harness(job)
    harness.discovery.discover_facilities.return_value = []
    harness.persistence.persist_facilities.return_value = 0

    result = await harness.use_cases().execute(job.id)

    assert result.status is ScrapingJobStatus.SUCCEEDED
    assert result.result_reference == "facilities:0"
    assert harness.attempts[0].status is JobAttemptStatus.SUCCEEDED


async def test_execute_invalid_category_code_is_permanent_failure() -> None:
    job = _job()
    harness = _Harness(job)
    harness.discovery.discover_facilities.side_effect = InvalidCategoryCode("bad code")

    result = await harness.use_cases().execute(job.id)

    assert result.status is ScrapingJobStatus.PERMANENT_FAILURE
    harness.persistence.persist_facilities.assert_not_awaited()
    assert harness.attempts[0].error_code == "invalid_category_code"


async def test_execute_invalid_discovery_input_is_permanent_failure() -> None:
    job = _job()
    harness = _Harness(job)
    harness.discovery.discover_facilities.side_effect = InvalidSearchRadius("bad radius")

    result = await harness.use_cases().execute(job.id)

    assert result.status is ScrapingJobStatus.PERMANENT_FAILURE
    harness.persistence.persist_facilities.assert_not_awaited()
    assert harness.attempts[0].error_code == "invalid_discovery_input"


async def test_execute_unknown_persistence_failure_surfaces_for_retry() -> None:
    job = _job()
    harness = _Harness(job)
    harness.persistence.persist_facilities.side_effect = RuntimeError("db down")

    with pytest.raises(RuntimeError, match="db down"):
        await harness.use_cases().execute(job.id)

    assert job.status is ScrapingJobStatus.SCRAPING
    assert harness.attempts[0].status is JobAttemptStatus.RUNNING


async def test_execute_transient_persistence_failure_is_retryable() -> None:
    job = _job()
    harness = _Harness(job)
    harness.persistence.persist_facilities.side_effect = TransientFacilityPersistenceError("connection reset")

    result = await harness.use_cases().execute(job.id)

    assert result.status is ScrapingJobStatus.RETRYABLE_FAILURE
    assert harness.attempts[0].status is JobAttemptStatus.RETRYABLE_FAILURE
    assert harness.attempts[0].error_code == "transient_persistence_failure"
    assert harness.attempts[0].next_retry_at is not None


async def test_execute_exhausted_retries_become_permanent() -> None:
    job = _job()
    job.retry_policy = RetryPolicy(max_attempts=2, delay_seconds=60)
    harness = _Harness(job)
    harness.attempts.append(
        JobAttempt.start(
            scraping_job_id=job.id,
            phase=JobAttemptPhase.SCRAPER,
            attempt_number=1,
            at=NOW,
        )
    )
    harness.attempts[0].status = JobAttemptStatus.RETRYABLE_FAILURE
    harness.discovery.discover_facilities.side_effect = DiscoveryProviderUnavailable("down")

    result = await harness.use_cases().execute(job.id)

    assert result.status is ScrapingJobStatus.PERMANENT_FAILURE
    assert harness.attempts[-1].attempt_number == 2
    assert harness.attempts[-1].status is JobAttemptStatus.PERMANENT_FAILURE


async def test_discovery_adapter_builds_command_from_job() -> None:
    job = _job()
    discovery = AsyncMock()
    discovery.discover_facilities.return_value = (_nearby(),)
    adapter = DiscoveryFacilityDiscoveryAdapter(discovery)

    result = await adapter.discover_facilities(job)

    assert result == (_nearby(),)
    discovery.discover_facilities.assert_awaited_once_with(
        DiscoverFacilitiesCommand(
            center=DiscoveryCoordinates(latitude=7.2906, longitude=80.6337),
            radius_meters=1000,
            category_codes=("ACCOMMODATION_FACILITIES",),
            place_name="Kandy",
        )
    )


async def test_persistence_adapter_links_facility_to_job_destination() -> None:
    job = _job()
    nearby = _nearby()
    source_registry = AsyncMock()
    source_registry.resolve_category_ids.return_value = (uuid4(),)
    facility = MagicMock()
    facility.id = uuid4()
    source_registry.ensure_facility.return_value = facility
    adapter = SourceRegistryFacilityPersistenceAdapter(source_registry)

    persisted = await adapter.persist_facilities(job, [nearby])

    assert persisted == 1
    source_registry.ensure_facility.assert_awaited_once()
    link_command = source_registry.ensure_facility_link.await_args.args[0]
    assert link_command.destination_id == job.destination_id
    assert link_command.facility_id == facility.id
    assert link_command.distance_meters == 500.0
    source_registry.ensure_source_reference.assert_awaited_once()


async def test_persistence_adapter_falls_back_to_job_category_when_candidate_has_none() -> None:
    job = _job()
    candidate = FacilityCandidate(
        name="Mystery Stay",
        coordinates=DiscoveryCoordinates(latitude=7.292, longitude=80.635),
        category_codes=(),
        details="",
        source_urls=(),
    )
    nearby = NearbyFacility(facility=candidate, distance_meters=500.0)
    source_registry = AsyncMock()
    job_category_id = uuid4()
    source_registry.resolve_category_ids.return_value = (job_category_id,)
    facility = MagicMock()
    facility.id = uuid4()
    source_registry.ensure_facility.return_value = facility
    adapter = SourceRegistryFacilityPersistenceAdapter(source_registry)

    persisted = await adapter.persist_facilities(job, [nearby])

    assert persisted == 1
    resolve_call = source_registry.resolve_category_ids.await_args
    assert resolve_call.args[0] == ("ACCOMMODATION_FACILITIES",)
    facility_command = source_registry.ensure_facility.await_args.args[0]
    assert facility_command.category_ids == (job_category_id,)


async def test_persistence_adapter_retries_with_job_category_when_candidate_code_unknown_in_db() -> None:
    job = _job()
    candidate = FacilityCandidate(
        name="Lake View Hotel",
        coordinates=DiscoveryCoordinates(latitude=7.292, longitude=80.635),
        category_codes=("EV_CHARGING",),
        details="Hotel",
        source_urls=(),
    )
    nearby = NearbyFacility(facility=candidate, distance_meters=500.0)
    source_registry = AsyncMock()
    job_category_id = uuid4()
    source_registry.resolve_category_ids.side_effect = [
        InvalidCategoryAssignment("Unknown or wrong-type category codes: EV_CHARGING"),
        (job_category_id,),
    ]
    facility = MagicMock()
    facility.id = uuid4()
    source_registry.ensure_facility.return_value = facility
    adapter = SourceRegistryFacilityPersistenceAdapter(source_registry)

    persisted = await adapter.persist_facilities(job, [nearby])

    assert persisted == 1
    assert source_registry.resolve_category_ids.await_count == 2
    assert source_registry.resolve_category_ids.await_args_list[0].args[0] == (
        "ACCOMMODATION_FACILITIES",
        "EV_CHARGING",
    )
    assert source_registry.resolve_category_ids.await_args_list[1].args[0] == ("ACCOMMODATION_FACILITIES",)
    facility_command = source_registry.ensure_facility.await_args.args[0]
    assert facility_command.category_ids == (job_category_id,)


async def test_persistence_adapter_maps_database_errors_to_transient_failure() -> None:
    job = _job()
    source_registry = AsyncMock()
    source_registry.resolve_category_ids.return_value = (uuid4(),)
    source_registry.ensure_facility.side_effect = OperationalError("INSERT", {}, Exception("connection lost"))
    adapter = SourceRegistryFacilityPersistenceAdapter(source_registry)

    with pytest.raises(TransientFacilityPersistenceError):
        await adapter.persist_facilities(job, [_nearby()])


async def test_persistence_adapter_translates_integrity_errors_to_constraint_violation() -> None:
    job = _job()
    source_registry = AsyncMock()
    source_registry.resolve_category_ids.return_value = (uuid4(),)
    source_registry.ensure_facility.side_effect = IntegrityError("INSERT", {}, Exception("duplicate"))
    adapter = SourceRegistryFacilityPersistenceAdapter(source_registry)

    with pytest.raises(FacilityConstraintViolation):
        await adapter.persist_facilities(job, [_nearby()])


async def test_persistence_adapter_propagates_programming_errors() -> None:
    job = _job()
    source_registry = AsyncMock()
    source_registry.resolve_category_ids.return_value = (uuid4(),)
    source_registry.ensure_facility.side_effect = ProgrammingError("SELECT", {}, Exception("syntax error"))
    adapter = SourceRegistryFacilityPersistenceAdapter(source_registry)

    with pytest.raises(ProgrammingError):
        await adapter.persist_facilities(job, [_nearby()])


async def test_execute_constraint_violation_is_permanent_failure() -> None:
    job = _job()
    harness = _Harness(job)
    harness.persistence.persist_facilities.side_effect = FacilityConstraintViolation("constraint violated")

    result = await harness.use_cases().execute(job.id)

    assert result.status is ScrapingJobStatus.PERMANENT_FAILURE
    assert harness.attempts[0].error_code == "facility_constraint_violation"


async def test_execute_programming_error_propagates_without_permanent_failure() -> None:
    job = _job()
    harness = _Harness(job)
    harness.persistence.persist_facilities.side_effect = ProgrammingError("SELECT", {}, Exception("syntax error"))

    with pytest.raises(ProgrammingError):
        await harness.use_cases().execute(job.id)

    assert job.status is ScrapingJobStatus.SCRAPING


def _parent_and_jobs() -> tuple[ParentExecution, ScrapingJob, ScrapingJob]:
    parent = ParentExecution.start(trigger_type=TriggerType.MANUAL, gn_identifiers=("GN-001",), at=NOW)
    snapshot = [
        DiscoverySnapshotItem(
            destination_id=uuid4(),
            place_name="First place",
            latitude=7.29,
            longitude=80.63,
            category_id=uuid4(),
            category_code="ACCOMMODATION_FACILITIES",
            facility_category_name="Accommodation",
        ),
        DiscoverySnapshotItem(
            destination_id=uuid4(),
            place_name="Second place",
            latitude=7.29,
            longitude=80.63,
            category_id=uuid4(),
            category_code="FOOD_BEVERAGE_FACILITIES",
            facility_category_name="Food & Beverage",
        ),
    ]
    first, second = parent.create_child_jobs(discovery_snapshot=snapshot, at=NOW)
    return parent, first, second


async def test_parent_execute_runs_children_sequentially_and_updates_summary() -> None:
    parent, first, second = _parent_and_jobs()
    parent_repository = AsyncMock(spec=ParentExecutionRepository)
    parent_repository.get.return_value = parent
    job_repository = AsyncMock(spec=ScrapingJobRepository)
    job_repository.list_by_parent.return_value = [first, second]
    job_use_cases = AsyncMock()

    async def _execute(job_id: object) -> ScrapingJob:
        job = first if job_id == first.id else second
        job.status = ScrapingJobStatus.SUCCEEDED
        return job

    job_use_cases.execute.side_effect = _execute
    use_cases = ParentExecutionUseCases(
        repository=parent_repository,
        scraping_job_repository=job_repository,
        occurrence_repository=AsyncMock(),
        events=MagicMock(),
        discovery_snapshot_repository=AsyncMock(),
        job_use_cases=job_use_cases,
        clock=lambda: NOW,
    )

    result = await use_cases.execute(parent.id)

    assert [call.args[0] for call in job_use_cases.execute.await_args_list] == [first.id, second.id]
    assert result.status is ParentExecutionStatus.SUCCEEDED
    assert result.succeeded_count == 2
    assert result.total_count == 2
    assert result.completed_at == NOW
    assert parent_repository.update.await_count == 2


async def test_parent_execute_stops_when_job_is_retryable() -> None:
    parent, first, second = _parent_and_jobs()
    parent_repository = AsyncMock(spec=ParentExecutionRepository)
    parent_repository.get.return_value = parent
    job_repository = AsyncMock(spec=ScrapingJobRepository)
    job_repository.list_by_parent.return_value = [first, second]
    job_use_cases = AsyncMock()

    async def _execute(job_id: object) -> ScrapingJob:
        assert job_id == first.id
        first.status = ScrapingJobStatus.RETRYABLE_FAILURE
        return first

    job_use_cases.execute.side_effect = _execute
    use_cases = ParentExecutionUseCases(
        repository=parent_repository,
        scraping_job_repository=job_repository,
        occurrence_repository=AsyncMock(),
        events=MagicMock(),
        discovery_snapshot_repository=AsyncMock(),
        job_use_cases=job_use_cases,
        clock=lambda: NOW,
    )

    result = await use_cases.execute(parent.id)

    job_use_cases.execute.assert_awaited_once_with(first.id)
    assert second.status is ScrapingJobStatus.QUEUED
    assert result.status is ParentExecutionStatus.RUNNING


async def test_parent_execute_with_no_children_succeeds() -> None:
    parent, _, _ = _parent_and_jobs()
    parent.discovery_completed = True
    parent_repository = AsyncMock(spec=ParentExecutionRepository)
    parent_repository.get.return_value = parent
    job_repository = AsyncMock(spec=ScrapingJobRepository)
    job_repository.list_by_parent.return_value = []
    job_use_cases = AsyncMock()
    use_cases = ParentExecutionUseCases(
        repository=parent_repository,
        scraping_job_repository=job_repository,
        occurrence_repository=AsyncMock(),
        events=MagicMock(),
        discovery_snapshot_repository=AsyncMock(),
        job_use_cases=job_use_cases,
        clock=lambda: NOW,
    )

    result = await use_cases.execute(parent.id)

    job_use_cases.execute.assert_not_awaited()
    assert result.status is ParentExecutionStatus.SUCCEEDED
    assert result.total_count == 0
    assert result.completed_at == NOW
    parent_repository.update.assert_awaited_once()
