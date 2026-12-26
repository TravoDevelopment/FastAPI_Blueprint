"""External catalog port for verifying destination and facility references."""

from abc import ABC, abstractmethod
from uuid import UUID

from app.modules.favorite_places.domain.value_objects import PlaceType


class PlaceCatalog(ABC):
    @abstractmethod
    async def exists(self, place_type: PlaceType, place_ref: UUID) -> bool:
        """Return True if the referenced destination or facility exists in Data Acquisition."""
