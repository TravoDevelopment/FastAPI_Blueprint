"""
USE CASES: the STEPS of each user action. No rules here (they are in policies.py, run by the entity).

Every method follows the same steps:
    1. turn the input into value objects   (they check the format: 422)
    2. load the source                     (repository: 404)
    3. fetch the facts a rule needs        (e.g. "is this name taken?")
    4. call ONE entity method              (it checks its rule: 409, then changes the data)
    5. save                                (repository)
    6. publish the events                  (sent only after the commit)

A use case receives plain values (commands, ids) and returns entities, never HTTP objects. It never
commits (the request does) and never checks roles (the router's access check does). Its dependencies
are injected by container.py, so unit tests pass in-memory fakes.
"""

import builtins
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from app.modules.source_registry.application.ports import (
    CategoryRecord,
    DestinationPage,
    EmbeddingService,
    EventPublisher,
    FacilityCategorySnapshotRecord,
    FacilityPage,
    GraphRepository,
    LinkedFacilityRecord,
    OutboxRepository,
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
from app.modules.source_registry.domain.exceptions import (
    DestinationNotApprovedForFacility,
    DuplicateRegistryRecord,
    InvalidCategoryAssignment,
    InvalidFacilityLink,
    RecordNotReadyForAutoApproval,
)
from app.modules.source_registry.domain.policies import (
    build_destination_embedding_specs,
    build_facility_embedding_specs,
    ensure_category_assignments,
    ensure_destination_ready_for_auto_approval,
    ensure_facility_ready_for_auto_approval,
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
)

Clock = Callable[[], datetime]

_SENTINEL = object()  # marks "field not supplied" in UpdateSourceCommand


def utc_now() -> datetime:
    return datetime.now(UTC)


# ── Commands ───────────────────────────────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class RegisterSourceCommand:
    """Input of `register`."""

    name: str
    description: str | None
    source_urls: list[str]
    created_by: UUID


@dataclass(frozen=True, slots=True)
class UpdateSourceCommand:
    """
    Input of `update`: only the fields that are not None change.
    Use the sentinel `_SENTINEL` for description to distinguish "not supplied" from "explicitly null".
    """

    name: str | None = None
    # description=None means "clear it"; description=_SENTINEL means "not supplied"
    description: object = field(default_factory=lambda: _SENTINEL)
    source_urls: list[str] | None = None
    updated_by: UUID | None = None


@dataclass(frozen=True, slots=True)
class RegisterDestinationCommand:
    """Input of `register_destination`."""

    name: str
    gn_identifier: str
    latitude: float
    longitude: float
    category_ids: tuple[UUID, ...]
    description: dict[str, str] = field(default_factory=dict)
    youtube_urls: tuple[str, ...] = ()
    image_urls: tuple[str, ...] = ()
    payload: dict[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class RegisterFacilityCommand:
    """Input of `register_facility`."""

    name: str
    latitude: float
    longitude: float
    category_ids: tuple[UUID, ...]
    details: dict[str, str] | None = None
    payload: dict[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class AutoApprovalResult:
    """Counts returned by the two-phase automated approval pipeline."""

    destinations_approved: int
    facilities_approved: int
    skipped: int


@dataclass(frozen=True, slots=True)
class LinkFacilityCommand:
    """Input of `link_facility`."""

    destination_id: UUID
    facility_id: UUID
    distance_meters: float
    distance_type: str = "haversine"


@dataclass(frozen=True, slots=True)
class AddSourceReferenceCommand:
    """Input of `add_source_reference`."""

    url: str
    destination_id: UUID | None = None
    facility_id: UUID | None = None


@dataclass(frozen=True, slots=True)
class CreateCategoryCommand:
    """Input of `create_category`."""

    code: str
    name: str
    type: CategoryType
    is_active: bool = True
    parent_category_id: UUID | None = None
    category_id: UUID | None = None


# ── Use cases ──────────────────────────────────────────────────────────────────────────────────────


class SourceRegistryUseCases:
    def __init__(
        self,
        repository: SourceRegistryRepository,
        events: EventPublisher,
        clock: Clock = utc_now,
        *,
        embedding_service: EmbeddingService | None = None,
        triple_extractor: TripleExtractor | None = None,
        graph_repository: GraphRepository | None = None,
        outbox_repository: OutboxRepository | None = None,
    ) -> None:
        self.repository = repository
        self.events = events
        self.clock = clock  # injected so tests can fix the time
        self.embedding_service = embedding_service
        self.triple_extractor = triple_extractor
        self.graph_repository = graph_repository
        self.outbox_repository = outbox_repository

    async def register(self, command: RegisterSourceCommand) -> AcquisitionSource:
        name = SourceName(command.name)  # 1. value objects
        description = SourceDescription(command.description)
        urls = SourceUrlList(command.source_urls)
        taken = await self.repository.name_exists(name)  # 3. fact
        source = AcquisitionSource.register(  # 4. entity
            name=name,
            description=description,
            source_urls=urls,
            created_by=command.created_by,
            name_taken=taken,
            at=self.clock(),
        )
        await self.repository.add(source)  # 5. save
        self.events.publish_after_commit(source.pull_events())  # 6. events
        return source

    async def get(self, source_id: UUID) -> AcquisitionSource:
        return await self.repository.get(source_id)

    async def list(
        self,
        *,
        is_enabled: bool | None,
        name_contains: str | None,
        offset: int,
        limit: int,
    ) -> SourcePage:
        return await self.repository.list(
            is_enabled=is_enabled,
            name_contains=name_contains,
            offset=offset,
            limit=limit,
        )

    async def update(self, source_id: UUID, command: UpdateSourceCommand) -> AcquisitionSource:
        source = await self.repository.get(source_id)  # 2. load
        now = self.clock()

        name_vo = SourceName(command.name) if command.name is not None else None  # 1. value objects
        desc_vo = (
            None if command.description is _SENTINEL else SourceDescription(command.description)  # type: ignore[arg-type]
        )
        url_vos = SourceUrlList(command.source_urls) if command.source_urls is not None else None

        name_taken = False
        if name_vo is not None:
            name_taken = await self.repository.name_exists(name_vo, except_id=source.id)  # 3. fact

        updated_by = command.updated_by or source.created_by
        source.update(  # 4. entity (raises SourceNotModified if no-op)
            name=name_vo,
            description=desc_vo,
            source_urls=url_vos,
            updated_by=updated_by,
            name_taken=name_taken,
            at=now,
        )
        return await self._save(source)  # 5+6. save + events

    async def enable(self, source_id: UUID, *, actor_id: UUID) -> AcquisitionSource:
        source = await self.repository.get(source_id)  # 2. load
        source.enable(updated_by=actor_id, at=self.clock())  # 4. entity
        return await self._save(source)

    async def disable(self, source_id: UUID, *, actor_id: UUID) -> AcquisitionSource:
        source = await self.repository.get(source_id)  # 2. load
        source.disable(updated_by=actor_id, at=self.clock())  # 4. entity
        return await self._save(source)

    async def delete(self, source_id: UUID) -> None:
        source = await self.repository.get(source_id)  # 2. load
        source.delete(at=self.clock())  # 4. entity (checks disabled)
        events = source.pull_events()
        await self.repository.delete(source_id)  # 5. save (may raise SourceInUse)
        self.events.publish_after_commit(events)  # 6. events

    async def _save(self, source: AcquisitionSource) -> AcquisitionSource:
        await self.repository.update(source)  # 5. save
        self.events.publish_after_commit(source.pull_events())  # 6. events
        return source

    async def register_destination(self, command: RegisterDestinationCommand) -> Destination:
        name = PlaceName(command.name)
        coordinates = Coordinates(command.latitude, command.longitude)
        found_types = await self.repository.get_category_types(command.category_ids)
        ensure_category_assignments(command.category_ids, found_types, expected=CategoryType.DESTINATION)
        existing = await self.repository.find_destination(name=name, gn_identifier=command.gn_identifier)
        destination = Destination.create(
            name=name,
            gn_identifier=command.gn_identifier,
            coordinates=coordinates,
            category_ids=command.category_ids,
            description=command.description,
            youtube_urls=command.youtube_urls,
            image_urls=command.image_urls,
            payload=command.payload,
            at=self.clock(),
            taken=existing is not None,
        )
        await self.repository.add_destination(destination)
        self.events.publish_after_commit(destination.pull_events())
        return destination

    async def register_facility(self, command: RegisterFacilityCommand) -> Facility:
        name = PlaceName(command.name)
        coordinates = Coordinates(command.latitude, command.longitude)
        found_types = await self.repository.get_category_types(command.category_ids)
        ensure_category_assignments(command.category_ids, found_types, expected=CategoryType.FACILITY)
        existing = await self.repository.find_facility(name=name, coordinates=coordinates)
        facility = Facility.create(
            name=name,
            coordinates=coordinates,
            category_ids=command.category_ids,
            details=command.details,
            payload=command.payload,
            at=self.clock(),
            taken=existing is not None,
        )
        await self.repository.add_facility(facility)
        self.events.publish_after_commit(facility.pull_events())
        return facility

    async def link_facility(self, command: LinkFacilityCommand) -> DestinationFacility:
        await self.repository.get_destination(command.destination_id)
        await self.repository.get_facility(command.facility_id)
        link = DestinationFacility.create(
            destination_id=command.destination_id,
            facility_id=command.facility_id,
            distance_meters=command.distance_meters,
            distance_type=command.distance_type,
        )
        await self.repository.add_destination_facility(link)
        return link

    async def add_source_reference(self, command: AddSourceReferenceCommand) -> SourceReference:
        url = ReferenceUrl(command.url)
        if command.destination_id is not None and command.facility_id is None:
            await self.repository.get_destination(command.destination_id)
        elif command.facility_id is not None and command.destination_id is None:
            await self.repository.get_facility(command.facility_id)
        source = SourceReference.create(
            url=url,
            destination_id=command.destination_id,
            facility_id=command.facility_id,
            at=self.clock(),
        )
        if await self.repository.source_reference_exists(
            url=url,
            destination_id=command.destination_id,
            facility_id=command.facility_id,
        ):
            raise DuplicateRegistryRecord("Source reference already exists for this record")
        await self.repository.add_source_reference(source)
        return source

    async def resolve_category_ids(self, codes: tuple[str, ...], *, expected: CategoryType) -> tuple[UUID, ...]:
        normalized = tuple(dict.fromkeys(code.strip().upper() for code in codes if code.strip()))
        if not normalized:
            return ()
        found = await self.repository.get_category_ids_by_codes(normalized, expected=expected)
        missing = [code for code in normalized if code not in found]
        if missing:
            raise InvalidCategoryAssignment(f"Unknown or wrong-type category codes: {', '.join(missing)}")
        return tuple(found[code] for code in normalized)

    async def ensure_destination(self, command: RegisterDestinationCommand) -> Destination:
        name = PlaceName(command.name)
        existing = await self.repository.find_destination(name=name, gn_identifier=command.gn_identifier)
        if existing is not None:
            return existing
        return await self.register_destination(command)

    async def ensure_facility(self, command: RegisterFacilityCommand) -> Facility:
        name = PlaceName(command.name)
        coordinates = Coordinates(command.latitude, command.longitude)
        existing = await self.repository.find_facility(name=name, coordinates=coordinates)
        if existing is None:
            try:
                return await self.register_facility(command)
            except DuplicateRegistryRecord:
                existing = await self.repository.find_facility(name=name, coordinates=coordinates)
                if existing is None:
                    raise

        found_types = await self.repository.get_category_types(command.category_ids)
        ensure_category_assignments(command.category_ids, found_types, expected=CategoryType.FACILITY)
        if existing.merge_categories(command.category_ids, at=self.clock()):
            await self.repository.update_facility(existing)
            self.events.publish_after_commit(existing.pull_events())
        return existing

    async def ensure_facility_link(self, command: LinkFacilityCommand) -> None:
        if await self.repository.link_exists(
            destination_id=command.destination_id,
            facility_id=command.facility_id,
        ):
            return
        try:
            await self.link_facility(command)
        except InvalidFacilityLink:
            if not await self.repository.link_exists(
                destination_id=command.destination_id,
                facility_id=command.facility_id,
            ):
                raise

    async def ensure_source_reference(self, command: AddSourceReferenceCommand) -> SourceReference | None:
        url = ReferenceUrl(command.url)
        if await self.repository.source_reference_exists(
            url=url,
            destination_id=command.destination_id,
            facility_id=command.facility_id,
        ):
            return None
        try:
            return await self.add_source_reference(command)
        except DuplicateRegistryRecord:
            if await self.repository.source_reference_exists(
                url=url,
                destination_id=command.destination_id,
                facility_id=command.facility_id,
            ):
                return None
            raise

    async def approve_destination(self, destination_id: UUID) -> Destination:
        destination = await self.repository.get_destination(destination_id)
        destination.approve(at=self.clock())
        await self.repository.update_destination(destination)
        self.events.publish_after_commit(destination.pull_events())
        return destination

    async def approve_facility(self, facility_id: UUID) -> Facility:
        facility = await self.repository.get_facility(facility_id)
        facility.approve(at=self.clock())
        await self.repository.update_facility(facility)
        self.events.publish_after_commit(facility.pull_events())
        return facility

    async def auto_approve_destinations(self, *, limit: int = 100) -> tuple[int, int]:
        """Phase 1: validate pending destinations and approve eligible ones."""
        pending = await self.repository.list_pending_destinations(limit=limit)
        approved = 0
        skipped = 0
        for destination in pending:
            refs = await self.repository.list_source_references(destination_id=destination.id, facility_id=None)
            try:
                ensure_destination_ready_for_auto_approval(destination, has_sources=bool(refs))
            except RecordNotReadyForAutoApproval:
                skipped += 1
                continue
            snapshot = {
                **destination.payload,
                "id": str(destination.id),
                "name": destination.name.value,
                "gn_identifier": destination.gn_identifier,
                "status": "approved",
            }
            destination.approve(at=self.clock(), payload=snapshot)
            await self.repository.update_destination(destination)
            self.events.publish_after_commit(destination.pull_events())
            approved += 1
        return approved, skipped

    async def auto_approve_facilities(self, *, limit: int = 100) -> tuple[int, int]:
        """Phase 2: approve pending facilities only when linked to an approved destination."""
        pending = await self.repository.list_pending_facilities_for_approved_destinations(limit=limit)
        approved = 0
        skipped = 0
        for facility in pending:
            has_approved_dest = await self.repository.has_approved_destination(facility.id)
            try:
                ensure_facility_ready_for_auto_approval(facility, has_approved_destination=has_approved_dest)
            except (RecordNotReadyForAutoApproval, DestinationNotApprovedForFacility):
                skipped += 1
                continue
            snapshot = {
                **facility.payload,
                "id": str(facility.id),
                "name": facility.name.value,
                "details": dict(facility.details),
                "status": "approved",
            }
            facility.approve(at=self.clock(), payload=snapshot)
            await self.repository.update_facility(facility)
            self.events.publish_after_commit(facility.pull_events())
            approved += 1
        return approved, skipped

    async def run_automated_approval_pipeline(self, *, limit: int = 100) -> AutoApprovalResult:
        """Runs Phase 1 (destinations) followed by Phase 2 (facilities)."""
        dest_approved, dest_skipped = await self.auto_approve_destinations(limit=limit)
        fac_approved, fac_skipped = await self.auto_approve_facilities(limit=limit)
        return AutoApprovalResult(
            destinations_approved=dest_approved,
            facilities_approved=fac_approved,
            skipped=dest_skipped + fac_skipped,
        )

    async def index_approved_destination(self, destination_id: UUID) -> None:
        """Generates typed pgvector embeddings and Neo4j triples for an approved destination."""
        context = await self.repository.get_destination_indexing_context(destination_id)
        if self.embedding_service is not None:
            specs = build_destination_embedding_specs(
                context.destination,
                category_names=[c.name for c in context.categories],
            )
            embeddings = await self.embedding_service.embed_specs(specs)
            await self.repository.upsert_embeddings(
                entity_type="destination",
                entity_id=context.destination.id,
                embeddings=embeddings,
            )
        if self.triple_extractor is not None and self.graph_repository is not None:
            triples = await self.triple_extractor.extract_from_destination(context)
            await self.graph_repository.upsert_triples(triples)

    async def index_approved_facility(self, facility_id: UUID) -> None:
        """Generates typed pgvector embeddings and Neo4j triples for an approved facility."""
        context = await self.repository.get_facility_indexing_context(facility_id)
        if self.embedding_service is not None:
            specs = build_facility_embedding_specs(
                context.facility,
                category_names=[c.name for c in context.categories],
            )
            embeddings = await self.embedding_service.embed_specs(specs)
            await self.repository.upsert_embeddings(
                entity_type="facility",
                entity_id=context.facility.id,
                embeddings=embeddings,
            )
        if self.triple_extractor is not None and self.graph_repository is not None:
            triples = await self.triple_extractor.extract_from_facility(context)
            await self.graph_repository.upsert_triples(triples)

    async def request_reindex_destination(self, destination_id: UUID) -> None:
        """Validates the destination exists and enqueues a re-index event in the outbox."""
        destination = await self.repository.get_destination(destination_id)
        if self.outbox_repository is not None:
            await self.outbox_repository.requeue_aggregate(
                event_type="DestinationApproved",
                aggregate_id=destination.id,
                now=self.clock(),
            )

    async def request_reindex_facility(self, facility_id: UUID) -> None:
        """Validates the facility exists and enqueues a re-index event in the outbox."""
        facility = await self.repository.get_facility(facility_id)
        if self.outbox_repository is not None:
            await self.outbox_repository.requeue_aggregate(
                event_type="FacilityApproved",
                aggregate_id=facility.id,
                now=self.clock(),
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
        return await self.repository.list_destinations(
            status=status,
            gn_identifier=gn_identifier,
            name_contains=name_contains,
            offset=offset,
            limit=limit,
        )

    async def get_destination(self, destination_id: UUID) -> Destination:
        return await self.repository.get_destination(destination_id)

    async def list_facilities(
        self,
        *,
        status: RecordStatus | None,
        name_contains: str | None,
        offset: int,
        limit: int,
    ) -> FacilityPage:
        return await self.repository.list_facilities(
            status=status,
            name_contains=name_contains,
            offset=offset,
            limit=limit,
        )

    async def get_facility(self, facility_id: UUID) -> Facility:
        return await self.repository.get_facility(facility_id)

    async def create_category(self, command: CreateCategoryCommand) -> CategoryRecord:
        name = PlaceName(command.name)
        parent: Category | None = None
        ancestor_ids: set[UUID] = set()
        if command.parent_category_id is not None:
            parent = await self.repository.get_category(command.parent_category_id)
            ancestor_ids = await self._collect_category_ancestors(parent)
        category = Category.create(
            code=command.code,
            name=name,
            category_type=command.type,
            is_active=command.is_active,
            parent=parent,
            ancestor_ids=ancestor_ids,
            category_id=command.category_id,
        )
        await self.repository.add_category(category)
        return category

    async def _collect_category_ancestors(self, parent: Category) -> set[UUID]:
        ancestors: set[UUID] = set()
        current_parent_id = parent.parent_category_id
        while current_parent_id is not None and current_parent_id not in ancestors:
            ancestors.add(current_parent_id)
            ancestor = await self.repository.get_category(current_parent_id)
            current_parent_id = ancestor.parent_category_id
        return ancestors

    async def get_category(self, category_id: UUID) -> CategoryRecord:
        return await self.repository.get_category(category_id)

    async def list_categories(
        self,
        *,
        category_type: CategoryType | None = None,
        active_only: bool = True,
        parent_category_id: UUID | None = None,
        roots_only: bool = False,
    ) -> builtins.list[CategoryRecord]:
        return await self.repository.list_categories(
            category_type=category_type,
            active_only=active_only,
            parent_category_id=parent_category_id,
            roots_only=roots_only,
        )

    async def list_category_children(
        self,
        category_id: UUID,
        *,
        active_only: bool = True,
    ) -> builtins.list[CategoryRecord]:
        await self.repository.get_category(category_id)
        return await self.repository.list_categories(
            category_type=None,
            active_only=active_only,
            parent_category_id=category_id,
        )

    async def list_destination_facilities(self, destination_id: UUID) -> builtins.list[LinkedFacilityRecord]:
        await self.repository.get_destination(destination_id)
        return await self.repository.list_destination_facilities(destination_id)

    async def list_source_references(
        self,
        *,
        destination_id: UUID | None = None,
        facility_id: UUID | None = None,
    ) -> builtins.list[SourceReference]:
        return await self.repository.list_source_references(
            destination_id=destination_id,
            facility_id=facility_id,
        )

    async def get_discovery_snapshot(
        self,
    ) -> builtins.list[tuple[UUID, str, UUID, str]]:
        """
        Distinct (destination x facility category) pairs reachable through the link tables:
        destination -> linked facilities -> each facility's facility-type categories.

        Returns tuples of (destination_id, destination_name, facility_category_id, facility_category_name).
        Used to build discovery snapshots for scraping jobs.
        """
        return await self.repository.get_discovery_snapshot()

    async def list_facility_category_snapshot(
        self,
        *,
        gn_identifiers: Sequence[str] | None = None,
    ) -> builtins.list[FacilityCategorySnapshotRecord]:
        """
        Read-only snapshot: every destination crossed with every facility-type category.

        When ``gn_identifiers`` is provided and non-empty, restricts destinations to those GN areas.
        Pairs each destination with each category whose type is 'facility'; destination-type
        categories are ignored. Writes nothing.
        """
        return await self.repository.list_facility_category_snapshot(gn_identifiers=gn_identifiers)
