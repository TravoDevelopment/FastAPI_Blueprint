"""EventPublisher adapter that stages indexing events into the Transactional Outbox."""

from collections.abc import Sequence
from dataclasses import asdict

from platform_kit.database import UnitOfWork

from app.core.logging import logger
from app.modules.source_registry.application.ports import EventPublisher, OutboxRepository
from app.modules.source_registry.domain.events import (
    DestinationApproved,
    DomainEvent,
    FacilityApproved,
    RegistryEvent,
)


class OutboxPublisher(EventPublisher):
    """Persists approval events in the same DB transaction and logs all events after commit."""

    def __init__(self, uow: UnitOfWork, outbox: OutboxRepository) -> None:
        self.uow = uow
        self.outbox = outbox

    def publish_after_commit(self, events: Sequence[DomainEvent | RegistryEvent]) -> None:
        if not events:
            return
        for event in events:
            if isinstance(event, (DestinationApproved, FacilityApproved)):
                self.outbox.stage_event(
                    event_type=event.name,
                    aggregate_id=event.record_id,
                    payload={"record_id": str(event.record_id), "occurred_at": event.occurred_at.isoformat()},
                )
        self.uow.after_commit(self._log, list(events))

    @staticmethod
    async def _log(events: list[DomainEvent | RegistryEvent]) -> None:
        for event in events:
            payload = {k: str(v) for k, v in asdict(event).items()}
            logger.info("domain_event_published", event_name=event.name, **payload)
