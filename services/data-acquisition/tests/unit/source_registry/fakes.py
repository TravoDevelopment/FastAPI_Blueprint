"""In-memory source registry ports for use-case tests."""

import builtins
from collections.abc import Sequence
from copy import deepcopy
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from app.modules.source_registry.application.ports import (
    CategoryRecord,
    DestinationIndexingContext,
    DestinationPage,
    EmbeddingService,
    EventPublisher,
    FacilityCategorySnapshotRecord,
    FacilityIndexingContext,
    FacilityPage,
    GeneratedEmbedding,
    GraphRepository,
    LinkedFacilityRecord,
    OutboxEventRecord,
    OutboxRepository,
    OutboxStatus,
    SourcePage,
    SourceRegistryRepository,
    TripleExtractor,
)
from app.modules.source_registry.domain.entities import (
    AcquisitionSource,
    Category,
    Destination,
    DestinationFacility,
    Facility,
    SourceReference,
)
from app.modules.source_registry.domain.events import DomainEvent, RegistryEvent
from app.modules.source_registry.domain.exceptions import (
    CategoryNotFound,
    DuplicateRegistryRecord,
    InvalidFacilityLink,
    RegistryRecordNotFound,
    SourceNotFound,
)
from app.modules.source_registry.domain.value_objects import (
    CategoryType,
    Coordinates,
    KnowledgeTriple,
    PlaceName,
    PropertyEmbeddingSpec,
    RecordStatus,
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
        self.embeddings: dict[tuple[str, UUID, str, str], GeneratedEmbedding] = {}
        self.category_records: dict[UUID, Category] = {}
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

    async def link_exists(self, *, destination_id: UUID, facility_id: UUID) -> bool:
        return (destination_id, facility_id) in self.links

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

    async def list_destinations(
        self,
        *,
        status: RecordStatus | None,
        gn_identifier: str | None,
        name_contains: str | None,
        offset: int,
        limit: int,
    ) -> DestinationPage:
        name_filter = name_contains.casefold() if name_contains is not None else None
        gn_filter = gn_identifier.strip() if gn_identifier is not None else None
        matches = sorted(
            (
                d
                for d in self.destinations.values()
                if (status is None or d.status is status)
                and (gn_filter is None or d.gn_identifier == gn_filter)
                and (name_filter is None or name_filter in d.name.value.casefold())
            ),
            key=lambda d: (d.name.value.casefold(), d.id),
        )
        return DestinationPage(destinations=deepcopy(matches[offset : offset + limit]), total=len(matches))

    async def list_facilities(
        self,
        *,
        status: RecordStatus | None,
        name_contains: str | None,
        offset: int,
        limit: int,
    ) -> FacilityPage:
        name_filter = name_contains.casefold() if name_contains is not None else None
        matches = sorted(
            (
                f
                for f in self.facilities.values()
                if (status is None or f.status is status)
                and (name_filter is None or name_filter in f.name.value.casefold())
            ),
            key=lambda f: (f.name.value.casefold(), f.id),
        )
        return FacilityPage(facilities=deepcopy(matches[offset : offset + limit]), total=len(matches))

    async def add_category(self, category: Category) -> None:
        if any(c.code == category.code for c in self.category_records.values()) or category.code in self.category_codes:
            raise DuplicateRegistryRecord(f"Category {category.code!r} already exists")
        self.category_records[category.id] = category
        if category.is_active:
            self.categories[category.id] = category.type
            self.category_codes[category.code] = (category.id, category.type)

    async def get_category(self, category_id: UUID) -> Category:
        record = self.category_records.get(category_id)
        if record is None:
            raise CategoryNotFound()
        return record

    async def list_categories(
        self,
        *,
        category_type: CategoryType | None,
        active_only: bool,
        parent_category_id: UUID | None = None,
        roots_only: bool = False,
    ) -> builtins.list[CategoryRecord]:
        if self.category_records:
            records = [
                c
                for c in self.category_records.values()
                if (category_type is None or c.type is category_type)
                and (not active_only or c.is_active)
                and (not roots_only or c.parent_category_id is None)
                and (parent_category_id is None or c.parent_category_id == parent_category_id)
            ]
        else:
            records = [
                CategoryRecord(id=cid, code=code, name=code.title(), type=ctype, is_active=True)
                for code, (cid, ctype) in self.category_codes.items()
                if (category_type is None or ctype is category_type) and (parent_category_id is None)
            ]
        return sorted(records, key=lambda r: (r.type.value, r.code))

    async def list_destination_facilities(self, destination_id: UUID) -> builtins.list[LinkedFacilityRecord]:
        linked = [
            LinkedFacilityRecord(
                facility=deepcopy(self.facilities[link.facility_id]),
                distance_meters=link.distance_meters,
                distance_type=link.distance_type,
            )
            for link in self.links.values()
            if link.destination_id == destination_id and link.facility_id in self.facilities
        ]
        return sorted(linked, key=lambda item: (item.distance_meters, item.facility.name.value.casefold()))

    async def list_source_references(
        self,
        *,
        destination_id: UUID | None,
        facility_id: UUID | None,
    ) -> builtins.list[SourceReference]:
        matches = [
            deepcopy(ref)
            for ref in self.source_references.values()
            if (destination_id is None or ref.destination_id == destination_id)
            and (facility_id is None or ref.facility_id == facility_id)
        ]
        return sorted(matches, key=lambda ref: ref.collected_at, reverse=True)

    async def get_discovery_snapshot(
        self,
    ) -> builtins.list[tuple[UUID, str, UUID, str]]:
        # Mirror the real adapter: destination -> linked facilities -> facility categories.
        category_names = {
            cid: code.title() for code, (cid, ctype) in self.category_codes.items() if ctype is CategoryType.FACILITY
        }
        pairs: set[tuple[UUID, str, UUID, str]] = set()
        for destination_id, facility_id in self.links:
            destination = self.destinations.get(destination_id)
            facility = self.facilities.get(facility_id)
            if destination is None or facility is None:
                continue
            for category_id in facility.category_ids:
                category_name = category_names.get(category_id)
                if category_name is not None:
                    pairs.add((destination.id, destination.name.value, category_id, category_name))
        return sorted(pairs, key=lambda p: (p[1].casefold(), p[3].casefold()))

    async def list_facility_category_snapshot(
        self,
        *,
        gn_identifiers: Sequence[str] | None = None,
    ) -> builtins.list[FacilityCategorySnapshotRecord]:
        # Mirror the real adapter: every destination x every facility-type category.
        facility_categories = sorted(
            (
                (cid, code, code.capitalize())
                for code, (cid, ctype) in self.category_codes.items()
                if ctype is CategoryType.FACILITY
            ),
            key=lambda item: item[2].casefold(),
        )
        allowed = set(gn_identifiers) if gn_identifiers else None
        destinations = sorted(
            (
                d
                for d in self.destinations.values()
                if (allowed is None or d.gn_identifier in allowed) and d.status is RecordStatus.APPROVED
            ),
            key=lambda d: (d.name.value.casefold(), d.id),
        )
        return [
            FacilityCategorySnapshotRecord(
                destination_id=destination.id,
                destination_name=destination.name.value,
                latitude=destination.coordinates.latitude,
                longitude=destination.coordinates.longitude,
                facility_category_id=category_id,
                facility_category_name=category_name,
                category_code=category_code,
            )
            for destination in destinations
            for category_id, category_code, category_name in facility_categories
        ]

    async def list_pending_destinations(self, *, limit: int) -> builtins.list[Destination]:
        pending = [d for d in self.destinations.values() if d.status is RecordStatus.PENDING]
        return deepcopy(pending[:limit])

    async def list_pending_facilities_for_approved_destinations(self, *, limit: int) -> builtins.list[Facility]:
        approved_dest_ids = {d.id for d in self.destinations.values() if d.status is RecordStatus.APPROVED}
        linked_fac_ids = {link.facility_id for link in self.links.values() if link.destination_id in approved_dest_ids}
        pending = [f for f in self.facilities.values() if f.status is RecordStatus.PENDING and f.id in linked_fac_ids]
        return deepcopy(pending[:limit])

    async def has_approved_destination(self, facility_id: UUID) -> bool:
        return any(
            link.facility_id == facility_id
            and (dest := self.destinations.get(link.destination_id)) is not None
            and dest.status is RecordStatus.APPROVED
            for link in self.links.values()
        )

    async def get_destination_indexing_context(self, destination_id: UUID) -> DestinationIndexingContext:
        dest = await self.get_destination(destination_id)
        cats = [self.category_records[cid] for cid in dest.category_ids if cid in self.category_records]
        refs = await self.list_source_references(destination_id=dest.id, facility_id=None)
        return DestinationIndexingContext(destination=dest, categories=cats, source_references=refs)

    async def get_facility_indexing_context(self, facility_id: UUID) -> FacilityIndexingContext:
        fac = await self.get_facility(facility_id)
        cats = [self.category_records[cid] for cid in fac.category_ids if cid in self.category_records]
        refs = await self.list_source_references(destination_id=None, facility_id=fac.id)
        approved_links = [
            deepcopy(link)
            for link in self.links.values()
            if link.facility_id == fac.id
            and (dest := self.destinations.get(link.destination_id)) is not None
            and dest.status is RecordStatus.APPROVED
        ]
        return FacilityIndexingContext(
            facility=fac,
            categories=cats,
            source_references=refs,
            approved_destination_links=approved_links,
        )

    async def get_destination_nested_json(self, destination_id: UUID) -> dict[str, Any]:
        dest = await self.get_destination(destination_id)
        linked = await self.list_destination_facilities(destination_id)
        return {
            "id": str(dest.id),
            "name": dest.name.value,
            "gn_identifier": dest.gn_identifier,
            "status": dest.status.value,
            "payload": dict(dest.payload),
            "facilities": [
                {
                    "id": str(item.facility.id),
                    "name": item.facility.name.value,
                    "distance_meters": item.distance_meters,
                    "payload": dict(item.facility.payload),
                }
                for item in linked
            ],
        }

    async def upsert_embeddings(
        self,
        *,
        entity_type: str,
        entity_id: UUID,
        embeddings: Sequence[GeneratedEmbedding],
    ) -> None:
        for emb in embeddings:
            self.embeddings[(entity_type, entity_id, emb.property_name, emb.embedding_type.value)] = emb


class FakeEventPublisher(EventPublisher):
    def __init__(self) -> None:
        self.scheduled: list[DomainEvent | RegistryEvent] = []

    def publish_after_commit(self, events: Sequence[DomainEvent | RegistryEvent]) -> None:
        self.scheduled.extend(events)


class FakeEmbeddingService(EmbeddingService):
    async def embed_specs(self, specs: Sequence[PropertyEmbeddingSpec]) -> list[GeneratedEmbedding]:
        return [
            GeneratedEmbedding(
                property_name=spec.property_name,
                embedding_type=spec.embedding_type,
                model_name="fake-embedding-model",
                vector=[0.1, 0.2, 0.3],
            )
            for spec in specs
        ]


class FakeTripleExtractor(TripleExtractor):
    async def extract_from_destination(self, context: DestinationIndexingContext) -> list[KnowledgeTriple]:
        return [
            KnowledgeTriple(
                subject_label="Destination",
                subject_id=str(context.destination.id),
                predicate="IN_CATEGORY",
                object_label="Category",
                object_id_or_value=str(cat.id),
            )
            for cat in context.categories
        ]

    async def extract_from_facility(self, context: FacilityIndexingContext) -> list[KnowledgeTriple]:
        return [
            KnowledgeTriple(
                subject_label="Destination",
                subject_id=str(link.destination_id),
                predicate="HAS_FACILITY",
                object_label="Facility",
                object_id_or_value=str(context.facility.id),
                properties={"distance_meters": link.distance_meters},
            )
            for link in context.approved_destination_links
        ]


class FakeGraphRepository(GraphRepository):
    def __init__(self) -> None:
        self.constraints_ensured = False
        self.triples: list[KnowledgeTriple] = []

    async def ensure_constraints(self) -> None:
        self.constraints_ensured = True

    async def upsert_triples(self, triples: Sequence[KnowledgeTriple]) -> None:
        self.triples.extend(triples)


class FakeOutboxRepository(OutboxRepository):
    def __init__(self) -> None:
        self.events: list[OutboxEventRecord] = []

    def stage_event(self, *, event_type: str, aggregate_id: UUID, payload: dict[str, Any]) -> None:
        now = datetime.now()
        self.events.append(
            OutboxEventRecord(
                id=uuid4(),
                event_type=event_type,
                aggregate_id=aggregate_id,
                payload=dict(payload),
                status=OutboxStatus.PENDING,
                attempts=0,
                max_attempts=5,
                next_retry_at=now,
                last_error=None,
                created_at=now,
            )
        )

    async def claim_due_events(self, *, limit: int, now: datetime) -> list[OutboxEventRecord]:
        return [e for e in self.events if e.status is OutboxStatus.PENDING and e.next_retry_at <= now][:limit]

    async def mark_processed(self, event_id: UUID, *, at: datetime) -> None:
        _ = at
        self.events = [
            e
            if e.id != event_id
            else OutboxEventRecord(
                id=e.id,
                event_type=e.event_type,
                aggregate_id=e.aggregate_id,
                payload=e.payload,
                status=OutboxStatus.PROCESSED,
                attempts=e.attempts,
                max_attempts=e.max_attempts,
                next_retry_at=e.next_retry_at,
                last_error=None,
                created_at=e.created_at,
            )
            for e in self.events
        ]

    async def mark_retry_or_failed(
        self,
        event_id: UUID,
        *,
        error: str,
        next_retry_at: datetime,
        at: datetime,
    ) -> OutboxStatus:
        _ = (event_id, error, next_retry_at, at)
        return OutboxStatus.PENDING

    async def requeue_aggregate(self, *, event_type: str, aggregate_id: UUID, now: datetime) -> None:
        _ = now
        self.stage_event(event_type=event_type, aggregate_id=aggregate_id, payload={"reindexed": True})
