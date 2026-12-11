"""HTTP request and response schemas for scraping jobs and their execution workflow."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from platform_kit.http.pagination import CamelModel, PageInfo
from pydantic import AwareDatetime, Field, StringConstraints

from app.modules.scraping_jobs.domain.entities import (
    JobAttempt,
    ParentExecution,
    ScheduleOccurrence,
    ScrapingJob,
    ScrapingSchedule,
)
from app.modules.scraping_jobs.domain.value_objects import (
    JobAttemptPhase,
    JobAttemptStatus,
    ParentExecutionStatus,
    RetryPolicy,
    ScheduleFrequency,
    ScheduleOccurrenceStatus,
    ScheduleType,
    ScrapingJobStatus,
    TriggerType,
)

NonBlankString = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
ScheduleNameText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=120)]


class CreateScrapingScheduleRequest(CamelModel):
    """Request body for creating a disabled recurring schedule."""

    name: ScheduleNameText
    next_run_at: AwareDatetime
    frequency: ScheduleFrequency = ScheduleFrequency.WEEKLY
    schedule_type: ScheduleType = ScheduleType.FACILITY
    interval_days: int = Field(default=7, ge=1, le=365)
    gn_identifiers: list[NonBlankString] = Field(min_length=1)


class CreateBulkScrapingSchedulesRequest(CamelModel):
    """Request body for creating staggered schedules across GN division groups."""

    name_prefix: str = Field(default="", max_length=80)
    next_run_at: AwareDatetime
    frequency: ScheduleFrequency = ScheduleFrequency.WEEKLY
    schedule_type: ScheduleType = ScheduleType.PLACE
    interval_days: int = Field(default=7, ge=1, le=365)
    group_indices: list[int] = Field(default_factory=list)
    enable_immediately: bool = False


class StartParentExecutionRequest(CamelModel):
    """Request body for starting a manual or scheduled parent execution."""

    trigger_type: TriggerType
    schedule_id: UUID | None = None
    occurrence_id: UUID | None = None
    schedule_type: ScheduleType = ScheduleType.FACILITY
    gn_identifiers: list[NonBlankString] = Field(min_length=1)


class ClaimScheduleOccurrenceRequest(CamelModel):
    """Schedule identifier required to claim an existing occurrence."""

    schedule_id: UUID


class RecordScrapingResultRequest(CamelModel):
    """Reference to the result produced by a scraper."""

    result_reference: NonBlankString


class FailScrapingJobRequest(CamelModel):
    """Failure details recorded for a scraping or review attempt."""

    error_code: NonBlankString
    retryable: bool


class RetryPolicyResponse(CamelModel):
    """Retry settings exposed with a scraping job."""

    max_attempts: int
    delay_seconds: int

    @classmethod
    def from_value(cls, retry_policy: RetryPolicy) -> "RetryPolicyResponse":
        return cls(
            max_attempts=retry_policy.max_attempts,
            delay_seconds=retry_policy.delay_seconds,
        )


class ScrapingJobResponse(CamelModel):
    """One child scraping job as returned by the API."""

    id: UUID
    parent_execution_id: UUID
    sequence: int
    destination_id: UUID
    place_name: str
    latitude: float
    longitude: float
    category_id: UUID | None
    category_code: str
    facility_category_name: str
    radius_meters: int
    status: ScrapingJobStatus
    result_reference: str | None
    retry_policy: RetryPolicyResponse
    created_at: datetime | None
    updated_at: datetime | None

    @classmethod
    def from_entity(cls, scraping_job: ScrapingJob) -> "ScrapingJobResponse":
        return cls(
            id=scraping_job.id,
            parent_execution_id=scraping_job.parent_execution_id,
            sequence=scraping_job.sequence.value,
            destination_id=scraping_job.destination_id,
            place_name=scraping_job.place_name,
            latitude=scraping_job.latitude,
            longitude=scraping_job.longitude,
            category_id=scraping_job.category_id,
            category_code=scraping_job.category_code,
            facility_category_name=scraping_job.facility_category_name,
            radius_meters=scraping_job.radius_meters,
            status=scraping_job.status,
            result_reference=scraping_job.result_reference,
            retry_policy=RetryPolicyResponse.from_value(scraping_job.retry_policy),
            created_at=scraping_job.created_at,
            updated_at=scraping_job.updated_at,
        )


class CreatedScrapingJobsResponse(CamelModel):
    """Child jobs created from a discovery snapshot."""

    items: list[ScrapingJobResponse]
    total_count: int


class ScrapingJobList(CamelModel):
    """One page of child jobs and its pagination metadata."""

    items: list[ScrapingJobResponse]
    page_info: PageInfo


class AllScrapingJobsResponse(CamelModel):
    """Every scraping job in the table, ordered by id."""

    items: list[ScrapingJobResponse]
    total_count: int


class ScrapingScheduleResponse(CamelModel):
    """One schedule, including its enabled and soft-deleted state."""

    id: UUID
    name: str
    frequency: ScheduleFrequency
    schedule_type: ScheduleType
    interval_days: int
    next_run_at: datetime
    gn_identifiers: list[str]
    is_enabled: bool
    is_deleted: bool
    created_at: datetime | None
    updated_at: datetime | None

    @classmethod
    def from_entity(cls, schedule: ScrapingSchedule) -> "ScrapingScheduleResponse":
        return cls(
            id=schedule.id,
            name=schedule.name.value,
            frequency=schedule.frequency,
            schedule_type=schedule.schedule_type,
            interval_days=schedule.interval_days,
            next_run_at=schedule.next_run_at,
            gn_identifiers=list(schedule.gn_identifiers),
            is_enabled=schedule.is_enabled,
            is_deleted=schedule.is_deleted,
            created_at=schedule.created_at,
            updated_at=schedule.updated_at,
        )


class AllScrapingSchedulesResponse(CamelModel):
    """Every scraping schedule, ordered by id."""

    items: list[ScrapingScheduleResponse]
    total_count: int


class BulkScrapingSchedulesResponse(CamelModel):
    """Schedules created across GN division groups."""

    items: list[ScrapingScheduleResponse]
    created_count: int


class ParentExecutionResponse(CamelModel):
    """Parent execution status and aggregate child-job summary."""

    id: UUID
    trigger_type: TriggerType
    schedule_type: ScheduleType
    status: ParentExecutionStatus
    schedule_id: UUID | None
    occurrence_id: UUID | None
    gn_identifiers: list[str]
    discovery_completed: bool
    created_at: datetime | None
    started_at: datetime | None
    completed_at: datetime | None
    total_count: int
    succeeded_count: int
    failed_count: int
    cancelled_count: int

    @classmethod
    def from_entity(cls, parent: ParentExecution) -> "ParentExecutionResponse":
        return cls(
            id=parent.id,
            trigger_type=parent.trigger_type,
            schedule_type=parent.schedule_type,
            status=parent.status,
            schedule_id=parent.schedule_id,
            occurrence_id=parent.occurrence_id,
            gn_identifiers=list(parent.gn_identifiers),
            discovery_completed=parent.discovery_completed,
            created_at=parent.created_at,
            started_at=parent.started_at,
            completed_at=parent.completed_at,
            total_count=parent.total_count,
            succeeded_count=parent.succeeded_count,
            failed_count=parent.failed_count,
            cancelled_count=parent.cancelled_count,
        )


class AllParentExecutionsResponse(CamelModel):
    """Every parent execution, ordered by id."""

    items: list[ParentExecutionResponse]
    total_count: int


class ScheduleOccurrenceResponse(CamelModel):
    """One schedule occurrence as returned by the API."""

    id: UUID
    schedule_id: UUID
    occurrence_key: str
    due_at: datetime
    status: ScheduleOccurrenceStatus
    parent_execution_id: UUID | None
    created_at: datetime | None

    @classmethod
    def from_entity(
        cls,
        occurrence: ScheduleOccurrence,
    ) -> "ScheduleOccurrenceResponse":
        return cls(
            id=occurrence.id,
            schedule_id=occurrence.schedule_id,
            occurrence_key=occurrence.occurrence_key.value,
            due_at=occurrence.due_at,
            status=occurrence.status,
            parent_execution_id=occurrence.parent_execution_id,
            created_at=occurrence.created_at,
        )


class AllScheduleOccurrencesResponse(CamelModel):
    """Every schedule occurrence, ordered by id."""

    items: list[ScheduleOccurrenceResponse]
    total_count: int


class JobAttemptResponse(CamelModel):
    """One attempt recorded for a scraping job."""

    id: UUID
    scraping_job_id: UUID
    phase: JobAttemptPhase
    attempt_number: int
    status: JobAttemptStatus
    started_at: datetime | None
    finished_at: datetime | None
    next_retry_at: datetime | None
    error_code: str | None

    @classmethod
    def from_entity(cls, attempt: JobAttempt) -> "JobAttemptResponse":
        return cls(
            id=attempt.id,
            scraping_job_id=attempt.scraping_job_id,
            phase=attempt.phase,
            attempt_number=attempt.attempt_number,
            status=attempt.status,
            started_at=attempt.started_at,
            finished_at=attempt.finished_at,
            next_retry_at=attempt.next_retry_at,
            error_code=attempt.error_code,
        )


class ScrapingJobAttemptsResponse(CamelModel):
    """Every attempt recorded for one scraping job."""

    items: list[JobAttemptResponse]
    total_count: int
