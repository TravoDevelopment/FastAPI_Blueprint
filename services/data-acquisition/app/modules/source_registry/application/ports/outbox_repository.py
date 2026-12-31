"""PORT: transactional outbox storage for reliable background indexing."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID


class OutboxStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    PROCESSED = "processed"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class OutboxEventRecord:
    """Snapshot of one outbox event row."""

    id: UUID
    event_type: str
    aggregate_id: UUID
    payload: dict[str, Any]
    status: OutboxStatus
    attempts: int
    max_attempts: int
    next_retry_at: datetime
    last_error: str | None
    created_at: datetime


class OutboxRepository(ABC):
    @abstractmethod
    def stage_event(self, *, event_type: str, aggregate_id: UUID, payload: dict[str, Any]) -> None:
        """Stages an outbox row in the current DB transaction (does not commit)."""

    @abstractmethod
    async def claim_due_events(self, *, limit: int, now: datetime) -> list[OutboxEventRecord]:
        """Claims pending events due for processing."""

    @abstractmethod
    async def mark_processed(self, event_id: UUID, *, at: datetime) -> None:
        """Marks an outbox event as successfully processed."""

    @abstractmethod
    async def mark_retry_or_failed(
        self,
        event_id: UUID,
        *,
        error: str,
        next_retry_at: datetime,
        at: datetime,
    ) -> OutboxStatus:
        """Increments attempts and schedules retry or transitions to dead-letter FAILED."""

    @abstractmethod
    async def requeue_aggregate(self, *, event_type: str, aggregate_id: UUID, now: datetime) -> None:
        """Enqueues a fresh pending outbox event for manual/API re-indexing."""
