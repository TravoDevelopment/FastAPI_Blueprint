"""Application orchestration for scraping schedules."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from app.modules.scraping_jobs.application.ports import (
    GnDivisionGroupProvider,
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
    ScheduleType,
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
    schedule_type: ScheduleType = ScheduleType.FACILITY
    interval_days: int = 7
    gn_identifiers: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class CreateBulkScrapingSchedulesCommand:
    """Input for creating staggered schedules across GN division groups."""

    next_run_at: datetime
    name_prefix: str = ""
    frequency: ScheduleFrequency = ScheduleFrequency.WEEKLY
    schedule_type: ScheduleType = ScheduleType.PLACE
    interval_days: int = 7
    group_indices: tuple[int, ...] = ()
    enable_immediately: bool = False


class ScrapingScheduleUseCases:
    """Coordinates schedule lifecycle operations."""

    def __init__(
        self,
        repository: ScrapingScheduleRepository,
        occurrence_repository: ScheduleOccurrenceRepository,
        gn_group_provider: GnDivisionGroupProvider | None = None,
        clock: Clock = utc_now,
    ) -> None:
        self.repository = repository
        self.occurrence_repository = occurrence_repository
        self.gn_group_provider = gn_group_provider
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
            schedule_type=command.schedule_type,
            interval_days=command.interval_days,
            gn_identifiers=command.gn_identifiers,
        )
        await self.repository.add(schedule)
        return schedule

    async def create_bulk_for_groups(self, command: CreateBulkScrapingSchedulesCommand) -> list[ScrapingSchedule]:
        """Creates one staggered schedule per GN division group spread across `interval_days`."""
        if command.frequency is not ScheduleFrequency.WEEKLY:
            raise InvalidScheduleFrequency("Only weekly recurrence is supported")
        if not 1 <= command.interval_days <= 365:
            raise InvalidScheduleInterval("Schedule interval must be between 1 and 365 days")
        if self.gn_group_provider is None:
            raise RuntimeError("GnDivisionGroupProvider is not configured")

        all_groups = await self.gn_group_provider.list_groups()
        if command.group_indices:
            wanted = set(command.group_indices)
            groups = [g for g in all_groups if g.group_index in wanted]
        else:
            groups = all_groups

        if not groups:
            raise ValueError("No GN division groups found")

        default_prefix = "Place Discovery" if command.schedule_type is ScheduleType.PLACE else "Facility Search"
        prefix = " ".join(command.name_prefix.split()) or default_prefix
        total_minutes = command.interval_days * 24 * 60
        total_groups = len(groups)
        now = self.clock()

        created: list[ScrapingSchedule] = []
        for idx, group in enumerate(groups):
            offset_minutes = (total_minutes * idx) // total_groups if total_groups > 1 else 0
            staggered_run = command.next_run_at + timedelta(minutes=offset_minutes)
            raw_name = f"{prefix} - {group.group_name}"[:120]
            schedule = ScrapingSchedule.create(
                name=ScheduleName(raw_name),
                next_run_at=staggered_run,
                at=now,
                frequency=command.frequency,
                schedule_type=command.schedule_type,
                interval_days=command.interval_days,
                gn_identifiers=group.gn_identifiers,
            )
            if command.enable_immediately:
                schedule.enable(at=now)
            await self.repository.add(schedule)
            created.append(schedule)
        return created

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
