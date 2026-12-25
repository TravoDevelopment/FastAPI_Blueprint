"""Repository behavior for due schedule occurrences: live schedules and claim locking."""

from datetime import UTC, datetime

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.scraping_jobs.domain.entities import ScheduleOccurrence, ScrapingSchedule
from app.modules.scraping_jobs.domain.value_objects import OccurrenceKey, ScheduleName
from app.modules.scraping_jobs.infrastructure.persistence.models import (
    ScheduleOccurrenceModel,
    ScrapingScheduleModel,
)
from app.modules.scraping_jobs.infrastructure.persistence.sqlalchemy_scraping_job_repository import (
    SqlAlchemyScheduleOccurrenceRepository,
    SqlAlchemyScrapingScheduleRepository,
)
from tests.conftest import engine

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)
DUE_AT = NOW


def _schedule(*, name: str, is_enabled: bool, is_deleted: bool = False) -> ScrapingSchedule:
    schedule = ScrapingSchedule.create(
        name=ScheduleName(name),
        next_run_at=DUE_AT,
        at=NOW,
        gn_identifiers=("GN-1",),
    )
    if is_enabled:
        schedule.enable(at=NOW)
    if is_deleted:
        schedule.delete(at=NOW)
    return schedule


def _occurrence(schedule: ScrapingSchedule) -> ScheduleOccurrence:
    return ScheduleOccurrence.create(
        schedule_id=schedule.id,
        occurrence_key=OccurrenceKey(DUE_AT.isoformat()),
        due_at=DUE_AT,
        at=NOW,
    )


async def test_list_due_only_returns_occurrences_for_live_schedules(db_session: AsyncSession) -> None:
    """Disabled and soft-deleted schedules never get their pending occurrences claimed."""
    schedule_repository = SqlAlchemyScrapingScheduleRepository(db_session)
    occurrence_repository = SqlAlchemyScheduleOccurrenceRepository(db_session)

    schedules = (
        _schedule(name="Enabled schedule", is_enabled=True),
        _schedule(name="Disabled schedule", is_enabled=False),
        _schedule(name="Deleted schedule", is_enabled=True, is_deleted=True),
    )
    occurrences = {schedule.id: _occurrence(schedule) for schedule in schedules}

    for schedule in schedules:
        await schedule_repository.add(schedule)
    for occurrence in occurrences.values():
        await occurrence_repository.add(occurrence)

    due = await occurrence_repository.list_due(at=NOW)

    assert [occurrence.id for occurrence in due] == [occurrences[schedules[0].id].id]


async def test_list_due_skips_rows_locked_by_another_connection() -> None:
    """A second worker cannot claim an occurrence that another transaction already locked."""
    schedule = _schedule(name="Locked schedule", is_enabled=True)
    occurrence = _occurrence(schedule)

    async with AsyncSession(bind=engine, expire_on_commit=False) as setup:
        await SqlAlchemyScrapingScheduleRepository(setup).add(schedule)
        await SqlAlchemyScheduleOccurrenceRepository(setup).add(occurrence)
        await setup.commit()

    try:
        async with engine.connect() as first_connection, engine.connect() as second_connection:
            async with first_connection.begin(), second_connection.begin():
                first_repository = SqlAlchemyScheduleOccurrenceRepository(
                    AsyncSession(bind=first_connection, expire_on_commit=False)
                )
                second_repository = SqlAlchemyScheduleOccurrenceRepository(
                    AsyncSession(bind=second_connection, expire_on_commit=False)
                )

                first_claim = await first_repository.list_due(at=NOW)
                second_claim = await second_repository.list_due(at=NOW)

                assert [item.id for item in first_claim] == [occurrence.id]
                assert second_claim == []
    finally:
        async with engine.begin() as connection:
            await connection.execute(
                delete(ScheduleOccurrenceModel).where(ScheduleOccurrenceModel.schedule_id == schedule.id)
            )
            await connection.execute(delete(ScrapingScheduleModel).where(ScrapingScheduleModel.id == schedule.id))
