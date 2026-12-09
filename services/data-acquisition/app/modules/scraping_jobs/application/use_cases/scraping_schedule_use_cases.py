"""Application orchestration for scraping schedules."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from app.modules.scraping_jobs.application.ports import (
    ScheduleOccurrenceRepository,
    ScrapingScheduleRepository,
)
from app.modules.scraping_jobs.domain.entities import ScheduleOccurrence, ScrapingSchedule
from app.modules.scraping_jobs.domain.exceptions import (
    InvalidScheduleFrequency,
    InvalidScheduleInterval,
)
from app.modules.scraping_jobs.domain.policies import (
    ensure_schedule_can_create_occurrence,
)
from app.modules.scraping_jobs.domain.value_objects import (
    OccurrenceKey,
    ScheduleFrequency,
    ScheduleName,
)

Clock = Callable[[], datetime]


def utc_now() -> datetime:
    """Returns the current timezone-aware UTC time."""
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class CreateScrapingScheduleCommand:
    """Input for creating a recurring scraping schedule."""

    name: str
    next_run_at: datetime
    frequency: ScheduleFrequency = ScheduleFrequency.WEEKLY
    interval_days: int = 7
    gn_identifiers: tuple[str, ...] = ()


class ScrapingScheduleUseCases:
    """Coordinates schedule lifecycle operations."""

    def __init__(
        self,
        repository: ScrapingScheduleRepository,
        occurrence_repository: ScheduleOccurrenceRepository,
        clock: Clock = utc_now,
    ) -> None:
        self.repository = repository
        self.occurrence_repository = occurrence_repository
        self.clock = clock

    async def get(self, schedule_id: UUID) -> ScrapingSchedule:
        """Loads one schedule."""
        return await self.repository.get(schedule_id)

    async def list_all(self) -> list[ScrapingSchedule]:
        """Lists every schedule."""
        return await self.repository.list_all()

    async def get_occurrence(self, occurrence_id: UUID) -> ScheduleOccurrence:
        """Loads one schedule occurrence."""
        return await self.occurrence_repository.get(occurrence_id)

    async def list_occurrences(self) -> list[ScheduleOccurrence]:
        """Lists every schedule occurrence."""
        return await self.occurrence_repository.list_all()

    async def create_occurrence(self, schedule_id: UUID) -> ScheduleOccurrence:
        """Creates a pending occurrence for a schedule's next-run timestamp."""
        schedule = await self.repository.get(schedule_id)
        ensure_schedule_can_create_occurrence(schedule)
        occurrence = ScheduleOccurrence.create(
            schedule_id=schedule.id,
            occurrence_key=OccurrenceKey(schedule.next_run_at.isoformat()),
            due_at=schedule.next_run_at,
            at=self.clock(),
        )
        await self.occurrence_repository.add(occurrence)
        return occurrence

    async def create_due_occurrences(self) -> list[ScheduleOccurrence]:
        """Creates occurrences for enabled schedules whose next run has arrived and advances them."""
        now = self.clock()
        created: list[ScheduleOccurrence] = []
        for schedule in await self.repository.list_enabled_due(at=now):
            occurrence_key = OccurrenceKey(schedule.next_run_at.isoformat())
            existing = await self.occurrence_repository.get_by_key(
                schedule_id=schedule.id,
                occurrence_key=occurrence_key,
            )
            if existing is None:
                created.append(await self.create_occurrence(schedule.id))
            schedule.advance_next_run(at=now)
            await self.repository.update(schedule)
        return created

    async def create(self, command: CreateScrapingScheduleCommand) -> ScrapingSchedule:
        """Creates a disabled schedule; enabling is a separate state transition."""
        if command.frequency is not ScheduleFrequency.WEEKLY:
            raise InvalidScheduleFrequency("Only weekly recurrence is supported")
        if not 1 <= command.interval_days <= 365:
            raise InvalidScheduleInterval("Schedule interval must be between 1 and 365 days")

        schedule = ScrapingSchedule.create(
            name=ScheduleName(command.name),
            next_run_at=command.next_run_at,
            at=self.clock(),
            frequency=command.frequency,
            interval_days=command.interval_days,
            gn_identifiers=command.gn_identifiers,
        )
        await self.repository.add(schedule)
        return schedule

    async def enable(self, schedule_id: UUID) -> ScrapingSchedule:
        """Enables an existing schedule."""
        schedule = await self.repository.get(schedule_id)
        schedule.enable(at=self.clock())
        await self.repository.update(schedule)
        return schedule

    async def disable(self, schedule_id: UUID) -> ScrapingSchedule:
        """Disables an existing schedule."""
        schedule = await self.repository.get(schedule_id)
        schedule.disable(at=self.clock())
        await self.repository.update(schedule)
        return schedule

    async def delete(self, schedule_id: UUID) -> ScrapingSchedule:
        """Soft-deletes an existing schedule."""
        schedule = await self.repository.get(schedule_id)
        schedule.delete(at=self.clock())
        await self.repository.update(schedule)
        return schedule
