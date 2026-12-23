"""
DOMAIN EVENTS: facts that happened, which other modules or services may react to.

The ENTITY records them when something changes (e.g. `AcquisitionSource.register` records
`SourceCreated`, `enable` records `SourceEnabled`). The USE CASE hands them to the `EventPublisher`
port, which publishes them only AFTER the database transaction commits, so nothing is announced for a
change that was rolled back. Today the publisher just logs them (infrastructure/logging_event_publisher.py).
"""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class DomainEvent:
    source_id: UUID
    occurred_at: datetime

    @property
    def name(self) -> str:
        return type(self).__name__


@dataclass(frozen=True, slots=True)
class SourceCreated(DomainEvent):
    source_name: str


@dataclass(frozen=True, slots=True)
class SourceUpdated(DomainEvent):
    pass


@dataclass(frozen=True, slots=True)
class SourceEnabled(DomainEvent):
    pass


@dataclass(frozen=True, slots=True)
class SourceDisabled(DomainEvent):
    pass


@dataclass(frozen=True, slots=True)
class SourceDeleted(DomainEvent):
    pass


@dataclass(frozen=True, slots=True)
class RegistryEvent:
    record_id: UUID
    occurred_at: datetime

    @property
    def name(self) -> str:
        return type(self).__name__


@dataclass(frozen=True, slots=True)
class DestinationApproved(RegistryEvent):
    pass


@dataclass(frozen=True, slots=True)
class FacilityApproved(RegistryEvent):
    pass
