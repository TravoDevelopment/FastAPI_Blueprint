"""SQLAlchemy adapter for the Transactional Outbox."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import config
from app.modules.source_registry.application.ports import (
    OutboxEventRecord,
    OutboxRepository,
    OutboxStatus,
)
from app.modules.source_registry.infrastructure.messaging.outbox_model import OutboxEventModel


class SqlAlchemyOutboxRepository(OutboxRepository):
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def stage_event(self, *, event_type: str, aggregate_id: UUID, payload: dict[str, Any]) -> None:
        now = datetime.now(UTC)
        row = OutboxEventModel(
            id=uuid4(),
            event_type=event_type,
            aggregate_id=aggregate_id,
            payload=dict(payload),
            status=OutboxStatus.PENDING.value,
            attempts=0,
            max_attempts=config.OUTBOX_MAX_ATTEMPTS,
            next_retry_at=now,
        )
        self.session.add(row)

    async def claim_due_events(self, *, limit: int, now: datetime) -> list[OutboxEventRecord]:
        stmt = (
            select(OutboxEventModel)
            .where(
                OutboxEventModel.status == OutboxStatus.PENDING.value,
                OutboxEventModel.next_retry_at <= now,
            )
            .order_by(OutboxEventModel.next_retry_at, OutboxEventModel.created_at)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        rows = list(await self.session.scalars(stmt))
        for row in rows:
            row.status = OutboxStatus.PROCESSING.value
        await self.session.flush()
        return [self._to_record(row) for row in rows]

    async def mark_processed(self, event_id: UUID, *, at: datetime) -> None:
        await self.session.execute(
            update(OutboxEventModel)
            .where(OutboxEventModel.id == event_id)
            .values(status=OutboxStatus.PROCESSED.value, processed_at=at, last_error=None)
        )

    async def mark_retry_or_failed(
        self,
        event_id: UUID,
        *,
        error: str,
        next_retry_at: datetime,
        at: datetime,
    ) -> OutboxStatus:
        row = await self.session.get(OutboxEventModel, event_id)
        if row is None:
            return OutboxStatus.FAILED
        row.attempts += 1
        row.last_error = error[:2000]
        if row.attempts >= row.max_attempts:
            row.status = OutboxStatus.FAILED.value
        else:
            backoff_seconds = min(3600, 30 * (2 ** (row.attempts - 1)))
            computed_retry = at + timedelta(seconds=backoff_seconds)
            row.next_retry_at = max(next_retry_at, computed_retry)
            row.status = OutboxStatus.PENDING.value
        await self.session.flush()
        return OutboxStatus(row.status)

    async def requeue_aggregate(self, *, event_type: str, aggregate_id: UUID, now: datetime) -> None:
        row = OutboxEventModel(
            id=uuid4(),
            event_type=event_type,
            aggregate_id=aggregate_id,
            payload={"record_id": str(aggregate_id), "reindexed": True},
            status=OutboxStatus.PENDING.value,
            attempts=0,
            max_attempts=config.OUTBOX_MAX_ATTEMPTS,
            next_retry_at=now,
        )
        self.session.add(row)
        await self.session.flush()

    @staticmethod
    def _to_record(row: OutboxEventModel) -> OutboxEventRecord:
        return OutboxEventRecord(
            id=row.id,
            event_type=row.event_type,
            aggregate_id=row.aggregate_id,
            payload=dict(row.payload),
            status=OutboxStatus(row.status),
            attempts=row.attempts,
            max_attempts=row.max_attempts,
            next_retry_at=row.next_retry_at,
            last_error=row.last_error,
            created_at=row.created_at,
        )
