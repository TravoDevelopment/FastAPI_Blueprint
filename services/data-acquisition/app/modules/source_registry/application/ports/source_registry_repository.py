"""
PORT (interface): what the use cases need from storage, without saying HOW it is stored.

The use cases only know this abstract class. Two classes implement it:
- `SqlAlchemySourceRegistryRepository` (infrastructure/persistence/): the real database, used by the app;
- `FakeSourceRegistryRepository` (tests/unit/source_registry/fakes.py): a dict in memory, used by unit tests.

To add a query: add an abstract method here, then implement it in both classes.
"""

import builtins
from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from app.modules.source_registry.application.ports.embedding_service import GeneratedEmbedding
from app.modules.source_registry.application.ports.triple_extractor import (
    DestinationIndexingContext,
    FacilityIndexingContext,
)
from app.modules.source_registry.domain.entities import (
    AcquisitionSource,
    Category,
    Destination,
    DestinationFacility,
    Facility,
    SourceReference,
)
from app.modules.source_registry.domain.value_objects import (
    CategoryType,
    Coordinates,
    PlaceName,
    RecordStatus,
    ReferenceUrl,
    SourceName,
)


@dataclass(frozen=True, slots=True)
class SourcePage:
    """One page of a list: the sources on the page and how many there are in total."""

    sources: list[AcquisitionSource]
    total: int


@dataclass(frozen=True, slots=True)
class DestinationPage:
    """One page of destinations and total count."""

    destinations: list[Destination]
    total: int


@dataclass(frozen=True, slots=True)
class FacilityPage:
    """One page of facilities and total count."""

    facilities: list[Facility]
    total: int


CategoryRecord = Category


@dataclass(frozen=True, slots=True)
class LinkedFacilityRecord:
    """Facility linked to a destination along with measured distance."""

    facility: Facility
    distance_meters: float
    distance_type: str


@dataclass(frozen=True, slots=True)
class FacilityCategorySnapshotRecord:
    """One destination paired with one facility-type category (read-only snapshot row)."""

    destination_id: UUID
    destination_name: str
    latitude: float
    longitude: float
    facility_category_id: UUID
    facility_category_name: str
    category_code: str = ""


class SourceRegistryRepository(ABC):
    @abstractmethod
    async def add(self, source: AcquisitionSource) -> None:
        """Stores a new source."""

    @abstractmethod
    async def get(self, source_id: UUID) -> AcquisitionSource:
        """Loads one source; raises `SourceNotFound` if the id does not exist."""

    @abstractmethod
    async def list(self, *, is_enabled: bool | None, name_contains: str | None, offset: int, limit: int) -> SourcePage:
        """One page of sources sorted by name, with optional filters."""

    @abstractmethod
    async def update(self, source: AcquisitionSource) -> None:
        """Saves the changes of an existing source."""

    @abstractmethod
    async def delete(self, source_id: UUID) -> None:
        """
        Permanently deletes the source row. The DB FK RESTRICT on scraping jobs ensures
        deletion is blocked when references exist; the adapter maps IntegrityError -> SourceInUse.
        """

    @abstractmethod
    async def name_exists(self, name: SourceName, *, except_id: UUID | None = None) -> bool:
        """True if another source (not `except_id`) already uses this name (the fact the policy needs)."""

    @abstractmethod
    async def add_destination(self, destination: Destination) -> None:
        """Stores a new destination and its category links."""

    @abstractmethod
    async def get_destination(self, destination_id: UUID) -> Destination:
        """Loads one destination; raises `RegistryRecordNotFound` if missing."""

    @abstractmethod
    async def update_destination(self, destination: Destination) -> None:
        """Saves changes to an existing destination."""

    @abstractmethod
    async def add_facility(self, facility: Facility) -> None:
        """Stores a new facility and its category links."""

    @abstractmethod
    async def get_facility(self, facility_id: UUID) -> Facility:
        """Loads one facility; raises `RegistryRecordNotFound` if missing."""

    @abstractmethod
    async def update_facility(self, facility: Facility) -> None:
        """Saves changes to an existing facility."""

    @abstractmethod
    async def get_category_types(self, category_ids: tuple[UUID, ...]) -> dict[UUID, CategoryType]:
        """Returns active category types keyed by category ID."""

    @abstractmethod
    async def add_destination_facility(self, link: DestinationFacility) -> None:
        """Links a destination and facility; raises `InvalidFacilityLink` if already linked."""

    @abstractmethod
    async def link_exists(self, *, destination_id: UUID, facility_id: UUID) -> bool:
        """True if this destination and facility are already linked."""

    @abstractmethod
    async def add_source_reference(self, source: SourceReference) -> None:
        """Stores a supporting source reference for a destination or facility."""

    @abstractmethod
    async def find_destination(self, *, name: PlaceName, gn_identifier: str) -> Destination | None:
        """Returns an existing destination matching normalized name + GN identifier, or None."""

    @abstractmethod
    async def find_facility(self, *, name: PlaceName, coordinates: Coordinates) -> Facility | None:
        """Returns an existing facility matching normalized name + coordinates, or None."""

    @abstractmethod
    async def get_category_ids_by_codes(self, codes: tuple[str, ...], *, expected: CategoryType) -> dict[str, UUID]:
        """Returns active category IDs keyed by uppercase code for the expected category type."""

    @abstractmethod
    async def source_reference_exists(
        self,
        *,
        url: ReferenceUrl,
        destination_id: UUID | None,
        facility_id: UUID | None,
    ) -> bool:
        """True if the same URL is already recorded for this destination or facility."""

    @abstractmethod
    async def list_destinations(
        self,
        *,
        status: RecordStatus | None,
        gn_identifier: str | None,
        name_contains: str | None,
        offset: int,
        limit: int,
    ) -> DestinationPage:
        """One page of destinations sorted by name, with optional filters."""

    @abstractmethod
    async def list_facilities(
        self,
        *,
        status: RecordStatus | None,
        name_contains: str | None,
        offset: int,
        limit: int,
    ) -> FacilityPage:
        """One page of facilities sorted by name, with optional filters."""

    @abstractmethod
    async def add_category(self, category: Category) -> None:
        """Stores a new category."""

    @abstractmethod
    async def get_category(self, category_id: UUID) -> Category:
        """Loads one category; raises `CategoryNotFound` if missing."""

    @abstractmethod
    async def list_categories(
        self,
        *,
        category_type: CategoryType | None,
        active_only: bool,
        parent_category_id: UUID | None = None,
        roots_only: bool = False,
    ) -> builtins.list[CategoryRecord]:
        """Reference categories ordered by type and code."""

    @abstractmethod
    async def list_destination_facilities(self, destination_id: UUID) -> builtins.list[LinkedFacilityRecord]:
        """Facilities linked to `destination_id` ordered by distance."""

    @abstractmethod
    async def list_source_references(
        self,
        *,
        destination_id: UUID | None,
        facility_id: UUID | None,
    ) -> builtins.list[SourceReference]:
        """Supporting source references filtered optionally by owner."""

    @abstractmethod
    async def get_discovery_snapshot(
        self,
    ) -> builtins.list[tuple[UUID, str, UUID, str]]:
        """
        Distinct (destination x facility category) pairs reachable through the link tables:
        destination -> linked facilities -> each facility's facility-type categories.

        Returns tuples of (destination_id, destination_name, facility_category_id, facility_category_name).
        Used to build discovery snapshots for scraping jobs.
        """

    @abstractmethod
    async def list_facility_category_snapshot(
        self,
        *,
        gn_identifiers: Sequence[str] | None = None,
    ) -> builtins.list[FacilityCategorySnapshotRecord]:
        """
        Read-only snapshot: every destination crossed with every facility-type category.

        When ``gn_identifiers`` is provided and non-empty, restricts destinations to those GN areas.
        Pairs each destination with each category whose type is 'facility'; destination-type
        categories are ignored. Ordered by destination name then category name.
        """

    @abstractmethod
    async def list_pending_destinations(self, *, limit: int) -> builtins.list[Destination]:
        """Loads a batch of PENDING destinations for automated approval."""

    @abstractmethod
    async def list_pending_facilities_for_approved_destinations(self, *, limit: int) -> builtins.list[Facility]:
        """Loads a batch of PENDING facilities linked to at least one APPROVED destination."""

    @abstractmethod
    async def has_approved_destination(self, facility_id: UUID) -> bool:
        """True if `facility_id` is linked to at least one APPROVED destination."""

    @abstractmethod
    async def get_destination_indexing_context(self, destination_id: UUID) -> DestinationIndexingContext:
        """Loads an approved destination with its categories and source references."""

    @abstractmethod
    async def get_facility_indexing_context(self, facility_id: UUID) -> FacilityIndexingContext:
        """Loads an approved facility with categories, source references, and approved destination links."""

    @abstractmethod
    async def get_destination_nested_json(self, destination_id: UUID) -> dict[str, Any]:
        """Single-query nested JSON read (SQL JOIN + jsonb_agg/jsonb_build_object) for a destination."""

    @abstractmethod
    async def upsert_embeddings(
        self,
        *,
        entity_type: str,
        entity_id: UUID,
        embeddings: Sequence[GeneratedEmbedding],
    ) -> None:
        """Idempotently stores typed property embeddings in pgvector."""
