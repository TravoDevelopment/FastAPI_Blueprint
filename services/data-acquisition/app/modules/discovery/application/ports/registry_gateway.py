from abc import ABC, abstractmethod
from uuid import UUID

from app.modules.discovery.domain.value_objects import DestinationCandidate, NearbyFacility


class RegistryGateway(ABC):
    @abstractmethod
    async def register_destination(self, candidate: DestinationCandidate, *, gn_identifier: str) -> UUID:
        """Register the destination and its sources as unverified in Source Registry."""

    @abstractmethod
    async def register_facility(self, *, destination_id: UUID, nearby: NearbyFacility) -> UUID:
        """Register the facility and its sources in Source Registry and link it to the destination."""
