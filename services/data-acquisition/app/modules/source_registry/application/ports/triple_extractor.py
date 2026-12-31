"""PORT: extracts knowledge triples from approved destinations, facilities, and source documents."""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.modules.source_registry.domain.entities import (
    Category,
    Destination,
    DestinationFacility,
    Facility,
    SourceReference,
)
from app.modules.source_registry.domain.value_objects import KnowledgeTriple


@dataclass(frozen=True, slots=True)
class DestinationIndexingContext:
    """Approved destination together with its categories and source references."""

    destination: Destination
    categories: list[Category]
    source_references: list[SourceReference]


@dataclass(frozen=True, slots=True)
class FacilityIndexingContext:
    """Approved facility together with its categories, source references, and approved destination links."""

    facility: Facility
    categories: list[Category]
    source_references: list[SourceReference]
    approved_destination_links: list[DestinationFacility]


class TripleExtractor(ABC):
    @abstractmethod
    async def extract_from_destination(self, context: DestinationIndexingContext) -> list[KnowledgeTriple]:
        """Extracts structural and document triples for an approved destination."""

    @abstractmethod
    async def extract_from_facility(self, context: FacilityIndexingContext) -> list[KnowledgeTriple]:
        """Extracts structural and document triples for an approved facility."""
