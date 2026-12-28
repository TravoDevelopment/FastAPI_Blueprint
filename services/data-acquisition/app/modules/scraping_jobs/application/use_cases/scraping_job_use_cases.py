"""Application orchestration for child scraping jobs."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from app.core.logging import logger
from app.modules.discovery.public import (
    DiscoveryProviderUnavailable,
    InvalidCategoryCode,
    InvalidCoordinates,
    InvalidSearchRadius,
)
from app.modules.scraping_jobs.application.ports import (
    EventPublisher,
    FacilityConstraintViolation,
    FacilityDiscoveryPort,
    FacilityPersistencePort,
    JobAttemptRepository,
    ScrapingJobPage,
    ScrapingJobRepository,
    TransientFacilityPersistenceError,
)
from app.modules.scraping_jobs.domain.entities import JobAttempt, ScrapingJob
from app.modules.scraping_jobs.domain.value_objects import (
    JobAttemptPhase,
    JobAttemptStatus,
)

Clock = Callable[[], datetime]


def utc_now() -> datetime:
    """Returns the current timezone-aware UTC time."""
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class RecordScrapingResultCommand:
    """Input for recording a scraper result."""

    result_reference: str


@dataclass(frozen=True, slots=True)
class FailScrapingJobCommand:
    """Input for recording a scraping or review failure."""

    error_code: str
    retryable: bool


class ScrapingJobUseCases:
    """Coordinates scraping-job state transitions, attempts, and facility-discovery execution."""

    def __init__(
        self,
        repository: ScrapingJobRepository,
        attempt_repository: JobAttemptRepository,
        events: EventPublisher,
        discovery: FacilityDiscoveryPort | None = None,
        persistence: FacilityPersistencePort | None = None,
        clock: Clock = utc_now,
    ) -> None:
        self.repository = repository
        self.attempt_repository = attempt_repository
        self.events = events
        self.discovery = discovery
        self.persistence = persistence
        self.clock = clock

    async def get(self, scraping_job_id: UUID) -> ScrapingJob:
        """Loads one child scraping job."""
        return await self.repository.get(scraping_job_id)

    async def list_all(self) -> list[ScrapingJob]:
        """Lists every scraping job in the table, ordered by id."""
        return await self.repository.list_all()

    async def list_by_parent(self, parent_execution_id: UUID) -> list[ScrapingJob]:
        """Lists child jobs belonging to one parent execution in discovery sequence."""
        return await self.repository.list_by_parent(parent_execution_id)

    async def list_retries_due(self) -> list[ScrapingJob]:
        """Lists retryable-failure jobs whose retry time has arrived."""
        return await self.repository.list_retries_due(at=self.clock())

    async def list_attempts(self, scraping_job_id: UUID) -> list[JobAttempt]:
        """Lists every attempt recorded for one scraping job."""
        await self.repository.get(scraping_job_id)
        return await self.attempt_repository.list_by_job(scraping_job_id)

    async def list_by_parent_page(
        self,
        parent_execution_id: UUID,
        *,
        offset: int,
        limit: int,
    ) -> ScrapingJobPage:
        """Returns a bounded page of jobs belonging to one parent execution."""
        return await self.repository.list_by_parent_page(
            parent_execution_id,
            offset=offset,
            limit=limit,
        )

    async def begin_scraping(self, scraping_job_id: UUID) -> ScrapingJob:
        """Moves a queued job into scraping after all earlier sibling jobs finish."""
        job = await self.repository.get(scraping_job_id)
        previous_jobs = await self.repository.list_previous_by_parent(
            job.parent_execution_id,
            sequence=job.sequence.value,
        )
        now = self.clock()
        job.begin_scraping(at=now, previous_jobs=previous_jobs)

        attempt = JobAttempt.start(
            scraping_job_id=job.id,
            phase=JobAttemptPhase.SCRAPER,
            attempt_number=await self._next_attempt_number(job.id),
            at=now,
        )
        await self.attempt_repository.add(attempt)
        return await self._save(job)

    async def record_result(
        self,
        scraping_job_id: UUID,
        command: RecordScrapingResultCommand,
    ) -> ScrapingJob:
        """Records a result reference after scraping succeeds."""
        job = await self.repository.get(scraping_job_id)
        job.accept_result_reference(
            result_reference=command.result_reference,
            at=self.clock(),
        )
        return await self._save(job)

    async def begin_review_handoff(self, scraping_job_id: UUID) -> ScrapingJob:
        """Moves a result from awaiting review into review handoff."""
        job = await self.repository.get(scraping_job_id)
        job.begin_review_handoff(at=self.clock())
        return await self._save(job)

    async def accept_review_handoff(self, scraping_job_id: UUID) -> ScrapingJob:
        """Marks a reviewed child job as succeeded."""
        job = await self.repository.get(scraping_job_id)
        job.accept_review_handoff(at=self.clock())
        return await self._save(job)

    async def execute(self, scraping_job_id: UUID) -> ScrapingJob:
        """Runs one child job end-to-end: begin → discover facilities → persist → succeed.

        Known transient failures (provider outage, connection loss, timeout) are
        recorded as retryable. Validation failures are permanent. Unexpected
        exceptions are logged and re-raised so the transaction rolls back and the
        worker retries the parent instead of silently converting a bug into a
        permanent job failure.
        """
        if self.discovery is None or self.persistence is None:
            raise RuntimeError("Facility discovery/persistence ports are not configured")

        job = await self.begin_scraping(scraping_job_id)
        try:
            facilities = await self.discovery.discover_facilities(job)
            persisted_count = await self.persistence.persist_facilities(job, facilities)
        except DiscoveryProviderUnavailable:
            return await self._fail_execution(job, error_code="discovery_provider_unavailable", retryable=True)
        except TransientFacilityPersistenceError:
            return await self._fail_execution(job, error_code="transient_persistence_failure", retryable=True)
        except FacilityConstraintViolation:
            return await self._fail_execution(job, error_code="facility_constraint_violation", retryable=False)
        except InvalidCategoryCode:
            return await self._fail_execution(job, error_code="invalid_category_code", retryable=False)
        except (InvalidCoordinates, InvalidSearchRadius):
            return await self._fail_execution(job, error_code="invalid_discovery_input", retryable=False)
        except Exception as error:
            logger.exception(
                "scraping_job_execution_failed",
                scraping_job_id=str(job.id),
                error=str(error),
            )
            raise

        job.accept_result_reference(result_reference=f"facilities:{persisted_count}", at=self.clock())
        job.begin_review_handoff(at=self.clock())
        job.accept_review_handoff(at=self.clock())
        await self._mark_latest_attempt_succeeded(job.id, at=self.clock())
        return await self._save(job)

    async def _fail_execution(self, job: ScrapingJob, *, error_code: str, retryable: bool) -> ScrapingJob:
        """Records an execution failure, honouring the job's bounded retry policy."""
        now = self.clock()
        attempts = await self.attempt_repository.list_by_job(job.id)
        attempt_number = max((attempt.attempt_number for attempt in attempts), default=1)
        effective_retryable = retryable and attempt_number < job.retry_policy.max_attempts
        job.fail(error_code=error_code, retryable=effective_retryable, at=now)
        await self._mark_latest_attempt_failed(
            scraping_job_id=job.id,
            retryable=effective_retryable,
            error_code=error_code,
            at=now,
        )
        return await self._save(job)

    async def _mark_latest_attempt_succeeded(self, scraping_job_id: UUID, *, at: datetime) -> None:
        attempts = await self.attempt_repository.list_by_job(scraping_job_id)
        running = [attempt for attempt in attempts if attempt.status is JobAttemptStatus.RUNNING]
        if not running:
            return
        latest = max(running, key=lambda attempt: attempt.attempt_number)
        latest.mark_successful(at=at)
        await self.attempt_repository.update(latest)

    async def fail(
        self,
        scraping_job_id: UUID,
        command: FailScrapingJobCommand,
    ) -> ScrapingJob:
        """Records a retryable or permanent job failure."""
        job = await self.repository.get(scraping_job_id)
        now = self.clock()
        job.fail(
            error_code=command.error_code,
            retryable=command.retryable,
            at=now,
        )
        await self._mark_latest_attempt_failed(
            scraping_job_id=job.id,
            retryable=command.retryable,
            error_code=command.error_code,
            at=now,
        )
        return await self._save(job)

    async def cancel(self, scraping_job_id: UUID) -> ScrapingJob:
        """Cancels a non-terminal scraping job."""
        job = await self.repository.get(scraping_job_id)
        job.cancel(at=self.clock())
        return await self._save(job)

    async def _next_attempt_number(self, scraping_job_id: UUID) -> int:
        attempts = await self.attempt_repository.list_by_job(scraping_job_id)
        return max((attempt.attempt_number for attempt in attempts), default=0) + 1

    async def _mark_latest_attempt_failed(
        self,
        *,
        scraping_job_id: UUID,
        retryable: bool,
        error_code: str,
        at: datetime,
    ) -> None:
        attempts = await self.attempt_repository.list_by_job(scraping_job_id)
        running = [attempt for attempt in attempts if attempt.status is JobAttemptStatus.RUNNING]
        if not running:
            return
        latest = max(running, key=lambda attempt: attempt.attempt_number)
        latest.mark_failed(
            retryable=retryable,
            error_code=error_code,
            at=at,
        )
        if retryable:
            # The retry policy is read through the job aggregate, where it remains owned.
            job = await self.repository.get(scraping_job_id)
            latest.schedule_bounded_retry(retry_policy=job.retry_policy, at=at)
        await self.attempt_repository.update(latest)

    async def _save(self, job: ScrapingJob) -> ScrapingJob:
        await self.repository.update(job)
        self.events.publish_after_commit(job.pull_events())
        return job
