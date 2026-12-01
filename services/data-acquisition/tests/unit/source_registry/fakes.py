"""In-memory source registry ports for use-case tests."""

from collections.abc import Sequence
from copy import deepcopy
from uuid import UUID

from app.modules.source_registry.application.ports import EventPublisher, SourcePage, SourceRegistryRepository
from app.modules.source_registry.domain.entities import (
    AcquisitionSource,
    Destination,
    DestinationFacility,
    Facility,
    SourceReference,
)
from app.modules.source_registry.domain.events import DomainEvent, RegistryEvent
from app.modules.source_registry.domain.exceptions import (
    DuplicateRegistryRecord,
    InvalidFacilityLink,
    RegistryRecordNotFound,
    SourceNotFound,
)
from app.modules.source_registry.domain.value_objects import (
    CategoryType,
    Coordinates,
    PlaceName,
    ReferenceUrl,
    SourceName,
)


class FakeSourceRegistryRepository(SourceRegistryRepository):
    def __init__(self) -> None:
        self.rows: dict[UUID, AcquisitionSource] = {}
        self.destinations: dict[UUID, Destination] = {}
        self.facilities: dict[UUID, Facility] = {}
        self.categories: dict[UUID, CategoryType] = {}
        self.category_codes: dict[str, tuple[UUID, CategoryType]] = {}
        self.links: dict[tuple[UUID, UUID], DestinationFacility] = {}
        self.source_references: dict[UUID, SourceReference] = {}

    @staticmethod
    def _row(source: AcquisitionSource) -> AcquisitionSource:
        """Copy the entity without persisting its pending domain events."""
        stored = deepcopy(source)
        stored.pull_events()
        return stored

    async def add(self, source: AcquisitionSource) -> None:
        self.rows[source.id] = self._row(source)

    async def get(self, source_id: UUID) -> AcquisitionSource:
        if source_id not in self.rows:
            raise SourceNotFound()
        return deepcopy(self.rows[source_id])

    async def list(self, *, is_enabled: bool | None, name_contains: str | None, offset: int, limit: int) -> SourcePage:
        name_filter = name_contains.casefold() if name_contains is not None else None
        matches = sorted(
            (
                source
                for source in self.rows.values()
                if (is_enabled is None or source.is_enabled is is_enabled)
                and (name_filter is None or name_filter in source.name.key)
            ),
            key=lambda source: (source.name.key, source.id),
        )
        return SourcePage(sources=deepcopy(matches[offset : offset + limit]), total=len(matches))

    async def update(self, source: AcquisitionSource) -> None:
        if source.id not in self.rows:
            raise SourceNotFound()
        self.rows[source.id] = self._row(source)

    async def delete(self, source_id: UUID) -> None:
        if self.rows.pop(source_id, None) is None:
            raise SourceNotFound()

    async def name_exists(self, name: SourceName, *, except_id: UUID | None = None) -> bool:
        return any(source.name.key == name.key and source.id != except_id for source in self.rows.values())

    async def add_destination(self, destination: Destination) -> None:
        stored = deepcopy(destination)
        stored.pull_events()
        self.destinations[destination.id] = stored

    async def get_destination(self, destination_id: UUID) -> Destination:
        if destination_id not in self.destinations:
            raise RegistryRecordNotFound()
        return deepcopy(self.destinations[destination_id])

    async def update_destination(self, destination: Destination) -> None:
        if destination.id not in self.destinations:
            raise RegistryRecordNotFound()
        stored = deepcopy(destination)
        stored.pull_events()
        self.destinations[destination.id] = stored

    async def add_facility(self, facility: Facility) -> None:
        stored = deepcopy(facility)
        stored.pull_events()
        self.facilities[facility.id] = stored

    async def get_facility(self, facility_id: UUID) -> Facility:
        if facility_id not in self.facilities:
            raise RegistryRecordNotFound()
        return deepcopy(self.facilities[facility_id])

    async def update_facility(self, facility: Facility) -> None:
        if facility.id not in self.facilities:
            raise RegistryRecordNotFound()
        stored = deepcopy(facility)
        stored.pull_events()
        self.facilities[facility.id] = stored

    async def get_category_types(self, category_ids: tuple[UUID, ...]) -> dict[UUID, CategoryType]:
        return {cid: self.categories[cid] for cid in category_ids if cid in self.categories}

    async def add_destination_facility(self, link: DestinationFacility) -> None:
        key = (link.destination_id, link.facility_id)
        if key in self.links:
            raise InvalidFacilityLink("Facility is already linked to this destination")
        self.links[key] = deepcopy(link)

    async def add_source_reference(self, source: SourceReference) -> None:
        if await self.source_reference_exists(
            url=source.url,
            destination_id=source.destination_id,
            facility_id=source.facility_id,
        ):
            raise DuplicateRegistryRecord("Source reference already exists")
        self.source_references[source.id] = deepcopy(source)

    async def find_destination(self, *, name: PlaceName, gn_identifier: str) -> Destination | None:
        key = name.value.casefold()
        gn = gn_identifier.strip()
        for dest in self.destinations.values():
            if dest.name.value.casefold() == key and dest.gn_identifier == gn:
                return deepcopy(dest)
        return None

    async def find_facility(self, *, name: PlaceName, coordinates: Coordinates) -> Facility | None:
        key = name.value.casefold()
        for fac in self.facilities.values():
            if fac.name.value.casefold() == key and fac.coordinates == coordinates:
                return deepcopy(fac)
        return None

    async def get_category_ids_by_codes(self, codes: tuple[str, ...], *, expected: CategoryType) -> dict[str, UUID]:
        result: dict[str, UUID] = {}
        for code in codes:
            normalized = code.strip().upper()
            entry = self.category_codes.get(normalized)
            if entry is not None and entry[1] is expected:
                result[normalized] = entry[0]
        return result

    async def source_reference_exists(
        self,
        *,
        url: ReferenceUrl,
        destination_id: UUID | None,
        facility_id: UUID | None,
    ) -> bool:
        return any(
            ref.url.value == url.value and ref.destination_id == destination_id and ref.facility_id == facility_id
            for ref in self.source_references.values()
        )


class FakeEventPublisher(EventPublisher):
    def __init__(self) -> None:
        self.scheduled: list[DomainEvent | RegistryEvent] = []

    def publish_after_commit(self, events: Sequence[DomainEvent | RegistryEvent]) -> None:
        self.scheduled.extend(events)
