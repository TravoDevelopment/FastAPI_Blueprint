"""PostgreSQL concurrency integration tests for scraping_jobs occurrence claiming."""

import asyncio
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from app.main import db
from app.modules.scraping_jobs.application.use_cases import ParentExecutionUseCases, ScrapingScheduleUseCases
from app.modules.scraping_jobs.application.use_cases.scraping_schedule_use_cases import CreateScrapingScheduleCommand
from app.modules.scraping_jobs.domain.exceptions import (
    InvalidScheduleOccurrenceState,
    ScheduleOccurrenceAlreadyClaimed,
)
from app.modules.scraping_jobs.infrastructure.persistence.models import (
    ParentExecutionModel,
    ScheduleOccurrenceModel,
    ScrapingScheduleModel,
)
from app.modules.scraping_jobs.infrastructure.persistence.sqlalchemy_scraping_job_repository import (
    SqlAlchemyParentExecutionRepository,
    SqlAlchemyScheduleOccurrenceRepository,
    SqlAlchemyScrapingJobRepository,
    SqlAlchemyScrapingScheduleRepository,
)

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)


class _NoopEvents:
    def publish_after_commit(self, _events: object) -> None:
        return None


class _NoopSnapshotRepo:
    async def get_discovery_snapshot(self, *, gn_identifiers: object = None) -> list[object]:
        _ = gn_identifiers
        return []


def _parent_use_cases(session: AsyncSession) -> ParentExecutionUseCases:
    return ParentExecutionUseCases(
        repository=SqlAlchemyParentExecutionRepository(session),
        scraping_job_repository=SqlAlchemyScrapingJobRepository(session),
        occurrence_repository=SqlAlchemyScheduleOccurrenceRepository(session),
        events=_NoopEvents(),  # type: ignore[arg-type]
        discovery_snapshot_repository=_NoopSnapshotRepo(),  # type: ignore[arg-type]
        schedule_repository=SqlAlchemyScrapingScheduleRepository(session),
        clock=lambda: NOW,
    )


async def test_concurrent_claim_scheduled_occurrence_allows_only_one_winner() -> None:
    """Two independent PostgreSQL sessions racing to claim an occurrence yield one winner."""
    schedule_id: UUID | None = None
    occurrence_id: UUID | None = None

    try:
        async with AsyncSession(db._engine, expire_on_commit=False) as setup_session:
            schedule_repo = SqlAlchemyScrapingScheduleRepository(setup_session)
            occ_repo = SqlAlchemyScheduleOccurrenceRepository(setup_session)
            sched_uc = ScrapingScheduleUseCases(schedule_repo, occ_repo, clock=lambda: NOW)
            schedule = await sched_uc.create(
                CreateScrapingScheduleCommand(
                    name=f"Claim race {uuid4().hex[:8]}",
                    next_run_at=NOW - timedelta(minutes=1),
                    gn_identifiers=("GN-RACE",),
                )
            )
            await sched_uc.enable(schedule.id)
            occurrence = await sched_uc.create_occurrence(schedule.id)
            schedule_id = schedule.id
            occurrence_id = occurrence.id
            await setup_session.commit()

        async def _try_claim() -> UUID | str:
            async with AsyncSession(db._engine, expire_on_commit=False) as session:
                try:
                    parent = await _parent_use_cases(session).claim_scheduled_occurrence(
                        occurrence_id=occurrence_id,
                        schedule_id=schedule_id,
                    )
                    await session.commit()
                    return parent.id
                except (ScheduleOccurrenceAlreadyClaimed, InvalidScheduleOccurrenceState) as exc:
                    await session.rollback()
                    return type(exc).__name__

        res_a, res_b = await asyncio.gather(_try_claim(), _try_claim())
        winners = [r for r in (res_a, res_b) if isinstance(r, UUID)]
        losers = [r for r in (res_a, res_b) if isinstance(r, str)]
        assert len(winners) == 1
        assert len(losers) == 1

        async with AsyncSession(db._engine, expire_on_commit=False) as verify_session:
            parent_count = await verify_session.scalar(
                sa.select(sa.func.count())
                .select_from(ParentExecutionModel)
                .where(ParentExecutionModel.occurrence_id == occurrence_id)
            )
            assert parent_count == 1
    finally:
        async with AsyncSession(db._engine, expire_on_commit=False) as cleanup_session:
            if occurrence_id is not None:
                await cleanup_session.execute(
                    sa.delete(ParentExecutionModel).where(ParentExecutionModel.occurrence_id == occurrence_id)
                )
                await cleanup_session.execute(
                    sa.delete(ScheduleOccurrenceModel).where(ScheduleOccurrenceModel.id == occurrence_id)
                )
            if schedule_id is not None:
                await cleanup_session.execute(
                    sa.delete(ScrapingScheduleModel).where(ScrapingScheduleModel.id == schedule_id)
                )
            await cleanup_session.commit()
