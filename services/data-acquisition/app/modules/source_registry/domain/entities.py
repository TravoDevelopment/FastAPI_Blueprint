"""
ENTITY: AcquisitionSource — the source registry's data, and the ONLY place where that data changes.

Every method follows the same 3 lines:
    1. check the rule        -> a function from policies.py (raises if not allowed)
    2. change the data       -> set the fields
    3. record the event      -> if something worth announcing happened

No rules are written here: they all live in policies.py. Use cases never set fields directly
(`source.is_enabled = True`); they call a method (`source.enable(...)`), so the rule always runs.

Plain Python: no FastAPI, Pydantic or SQLAlchemy. The table is a separate class (models.py).
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from app.modules.source_registry.domain.events import (
    DestinationApproved,
    DomainEvent,
    FacilityApproved,
    RegistryEvent,
    SourceCreated,
    SourceDeleted,
    SourceDisabled,
    SourceEnabled,
    SourceUpdated,
)
from app.modules.source_registry.domain.exceptions import InvalidCategoryCode
from app.modules.source_registry.domain.policies import (
    ensure_can_approve,
    ensure_can_archive,
    ensure_can_reject,
    ensure_can_update,
    ensure_destination_is_unique,
    ensure_details_changed,
    ensure_exactly_one_source_owner,
    ensure_facility_is_unique,
    ensure_gn_identifier_present,
    ensure_source_disabled,
    ensure_source_enabled,
    ensure_source_name_is_free,
    ensure_source_not_enabled,
    ensure_valid_category_parent,
    ensure_valid_distance,
)
from app.modules.source_registry.domain.value_objects import (
    CategoryType,
    Coordinates,
    PlaceName,
    RecordStatus,
    ReferenceUrl,
    SourceDescription,
    SourceName,
    SourceUrlList,
    VerificationStatus,
)


@dataclass(slots=True)
class AcquisitionSource:
    # --- Properties -------------------------------------------------------------------------------
    id: UUID
    name: SourceName
    description: SourceDescription
    is_enabled: bool
    source_urls: SourceUrlList
    created_by: UUID
    updated_by: UUID
    created_at: datetime | None = None
    updated_at: datetime | None = None
    _events: list[DomainEvent] = field(default_factory=list, repr=False, compare=False)

    # --- Changes: 1. rule  2. change  3. event ----------------------------------------------------

    @classmethod
    def register(
        cls,
        *,
        name: SourceName,
        description: SourceDescription,
        source_urls: SourceUrlList,
        created_by: UUID,
        name_taken: bool,
        at: datetime,
    ) -> "AcquisitionSource":
        ensure_source_name_is_free(name, taken=name_taken)  # 1. rule
        source = cls(  # 2. change
            id=uuid4(),
            name=name,
            description=description,
            is_enabled=False,
            source_urls=source_urls,
            created_by=created_by,
            updated_by=created_by,
            created_at=at,
            updated_at=at,
        )
        source._events.append(SourceCreated(source.id, at, source_name=name.value))  # 3. event
        return source

    def update(
        self,
        *,
        name: SourceName | None,
        description: SourceDescription | None,
        source_urls: SourceUrlList | None,
        updated_by: UUID,
        name_taken: bool,
        at: datetime,
    ) -> None:
        ensure_source_name_is_free(name, taken=name_taken)  # 1. rule
        ensure_details_changed(
            self,
            name=name,
            description_value=description.value if description is not None else ...,
            urls=source_urls,
        )  # 1. rule
        self.name, self.description, self.source_urls, self.updated_by, self.updated_at = (
            name or self.name,
            description or self.description,
            source_urls or self.source_urls,
            updated_by,
            at,
        )  # 2. change
        self._events.append(SourceUpdated(self.id, at))  # 3. event

    def enable(self, *, updated_by: UUID, at: datetime) -> None:
        ensure_source_enabled(self)  # 1. rule
        self.is_enabled, self.updated_by, self.updated_at = True, updated_by, at  # 2. change
        self._events.append(SourceEnabled(self.id, at))  # 3. event

    def disable(self, *, updated_by: UUID, at: datetime) -> None:
        ensure_source_not_enabled(self)  # 1. rule
        self.is_enabled, self.updated_by, self.updated_at = False, updated_by, at  # 2. change
        self._events.append(SourceDisabled(self.id, at))  # 3. event

    def delete(self, *, at: datetime) -> None:
        ensure_source_disabled(self)  # 1. rule
        self._events.append(SourceDeleted(self.id, at))  # 3. event

    # --- Events -----------------------------------------------------------------------------------

    def pull_events(self) -> list[DomainEvent]:
        """Returns and clears the events recorded since the last call (the use case publishes them)."""
        events, self._events = self._events, []
        return events


@dataclass(slots=True)
class Destination:
    id: UUID
    name: PlaceName
    gn_identifier: str
    coordinates: Coordinates
    category_ids: tuple[UUID, ...]
    description: dict[str, str]
    youtube_urls: tuple[str, ...] = ()
    image_urls: tuple[str, ...] = ()
    status: RecordStatus = RecordStatus.PENDING
    payload: dict[str, Any] = field(default_factory=dict)
    created_at: datetime | None = None
    updated_at: datetime | None = None
    _events: list[RegistryEvent] = field(default_factory=list, repr=False, compare=False)

    @classmethod
    def create(
        cls,
        *,
        name: PlaceName,
        gn_identifier: str,
        coordinates: Coordinates,
        category_ids: tuple[UUID, ...],
        description: dict[str, str],
        youtube_urls: tuple[str, ...] = (),
        image_urls: tuple[str, ...] = (),
        at: datetime,
        payload: dict[str, Any] | None = None,
        taken: bool = False,
    ) -> "Destination":
        ensure_gn_identifier_present(gn_identifier)
        ensure_destination_is_unique(name, taken=taken)
        return cls(
            id=uuid4(),
            name=name,
            gn_identifier=gn_identifier.strip(),
            coordinates=coordinates,
            category_ids=tuple(dict.fromkeys(category_ids)),
            description=dict(description),
            youtube_urls=tuple(dict.fromkeys(youtube_urls)),
            image_urls=tuple(dict.fromkeys(image_urls)),
            payload=dict(payload or {}),
            created_at=at,
            updated_at=at,
        )

    def update(
        self,
        *,
        name: PlaceName,
        coordinates: Coordinates,
        description: dict[str, str],
        youtube_urls: tuple[str, ...] | None = None,
        image_urls: tuple[str, ...] | None = None,
        at: datetime,
        payload: dict[str, Any] | None = None,
    ) -> None:
        ensure_can_update(self.status)
        self.name, self.coordinates, self.description, self.updated_at = name, coordinates, dict(description), at
        if youtube_urls is not None:
            self.youtube_urls = tuple(dict.fromkeys(youtube_urls))
        if image_urls is not None:
            self.image_urls = tuple(dict.fromkeys(image_urls))
        if payload is not None:
            self.payload = dict(payload)

    def approve(self, *, at: datetime, payload: dict[str, Any] | None = None) -> None:
        ensure_can_approve(self.status)
        self.status, self.updated_at = RecordStatus.APPROVED, at
        if payload is not None:
            self.payload = dict(payload)
        self._events.append(DestinationApproved(self.id, at))

    def reject(self, *, at: datetime) -> None:
        ensure_can_reject(self.status)
        self.status, self.updated_at = RecordStatus.REJECTED, at

    def archive(self, *, at: datetime) -> None:
        ensure_can_archive(self.status)
        self.status, self.updated_at = RecordStatus.ARCHIVED, at

    def pull_events(self) -> list[RegistryEvent]:
        events, self._events = self._events, []
        return events


@dataclass(slots=True)
class Facility:
    id: UUID
    name: PlaceName
    coordinates: Coordinates
    category_ids: tuple[UUID, ...]
    details: dict[str, str]
    status: RecordStatus = RecordStatus.PENDING
    payload: dict[str, Any] = field(default_factory=dict)
    created_at: datetime | None = None
    updated_at: datetime | None = None
    _events: list[RegistryEvent] = field(default_factory=list, repr=False, compare=False)

    @classmethod
    def create(
        cls,
        *,
        name: PlaceName,
        coordinates: Coordinates,
        category_ids: tuple[UUID, ...],
        details: dict[str, str] | None,
        at: datetime,
        payload: dict[str, Any] | None = None,
        taken: bool = False,
    ) -> "Facility":
        ensure_facility_is_unique(name, taken=taken)
        return cls(
            id=uuid4(),
            name=name,
            coordinates=coordinates,
            category_ids=tuple(dict.fromkeys(category_ids)),
            details=dict(details or {}),
            payload=dict(payload or {}),
            created_at=at,
            updated_at=at,
        )

    def update(
        self,
        *,
        name: PlaceName,
        coordinates: Coordinates,
        details: dict[str, str],
        at: datetime,
        payload: dict[str, Any] | None = None,
    ) -> None:
        ensure_can_update(self.status)
        self.name, self.coordinates, self.details, self.updated_at = name, coordinates, dict(details), at
        if payload is not None:
            self.payload = dict(payload)

    def merge_categories(self, category_ids: Sequence[UUID], *, at: datetime) -> bool:
        """Adds categories that are not assigned yet; returns whether the facility changed."""
        merged = tuple(dict.fromkeys((*self.category_ids, *category_ids)))
        if merged == self.category_ids:
            return False
        self.category_ids = merged
        self.updated_at = at
        return True

    def approve(self, *, at: datetime, payload: dict[str, Any] | None = None) -> None:
        ensure_can_approve(self.status)
        self.status, self.updated_at = RecordStatus.APPROVED, at
        if payload is not None:
            self.payload = dict(payload)
        self._events.append(FacilityApproved(self.id, at))

    def reject(self, *, at: datetime) -> None:
        ensure_can_reject(self.status)
        self.status, self.updated_at = RecordStatus.REJECTED, at

    def pull_events(self) -> list[RegistryEvent]:
        events, self._events = self._events, []
        return events


@dataclass(slots=True)
class DestinationFacility:
    destination_id: UUID
    facility_id: UUID
    distance_meters: float
    distance_type: str

    @classmethod
    def create(
        cls,
        *,
        destination_id: UUID,
        facility_id: UUID,
        distance_meters: float,
        distance_type: str = "haversine",
    ) -> "DestinationFacility":
        ensure_valid_distance(distance_meters)
        return cls(
            destination_id=destination_id,
            facility_id=facility_id,
            distance_meters=distance_meters,
            distance_type=distance_type.strip() or "haversine",
        )

    def update_distance(self, distance_meters: float) -> None:
        ensure_valid_distance(distance_meters)
        self.distance_meters = distance_meters


@dataclass(slots=True)
class SourceReference:
    id: UUID
    url: ReferenceUrl
    destination_id: UUID | None
    facility_id: UUID | None
    collected_at: datetime
    verification_status: VerificationStatus = VerificationStatus.PENDING
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @classmethod
    def create(
        cls,
        *,
        url: ReferenceUrl,
        destination_id: UUID | None = None,
        facility_id: UUID | None = None,
        at: datetime,
    ) -> "SourceReference":
        ensure_exactly_one_source_owner(destination_id=destination_id, facility_id=facility_id)
        return cls(
            id=uuid4(),
            url=url,
            destination_id=destination_id,
            facility_id=facility_id,
            collected_at=at,
            created_at=at,
            updated_at=at,
        )

    def mark_verified(self) -> None:
        self.verification_status = VerificationStatus.VERIFIED


@dataclass(frozen=True, slots=True)
class Category:
    """Reference category for destinations or facilities, supporting optional parent hierarchy."""

    id: UUID
    code: str
    name: str
    type: CategoryType
    is_active: bool = True
    parent_category_id: UUID | None = None

    @classmethod
    def create(
        cls,
        *,
        code: str,
        name: PlaceName,
        category_type: CategoryType,
        is_active: bool = True,
        parent: "Category | None" = None,
        ancestor_ids: set[UUID] | frozenset[UUID] = frozenset(),
        category_id: UUID | None = None,
    ) -> "Category":
        resolved_id = category_id or uuid4()
        normalized_code = code.strip().upper()
        if not normalized_code or len(normalized_code) > 100:
            raise InvalidCategoryCode("Category code must be 1-100 non-whitespace characters")
        if parent is not None:
            ensure_valid_category_parent(
                category_id=resolved_id,
                parent_id=parent.id,
                parent_type=parent.type,
                child_type=category_type,
                ancestor_ids=ancestor_ids,
            )
        return cls(
            id=resolved_id,
            code=normalized_code,
            name=name.value,
            type=category_type,
            is_active=is_active,
            parent_category_id=parent.id if parent is not None else None,
        )
