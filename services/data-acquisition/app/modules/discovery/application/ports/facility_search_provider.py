from abc import ABC, abstractmethod

from app.modules.discovery.domain.value_objects import Coordinates, FacilityCandidate, SearchRadius


class FacilitySearchProvider(ABC):
    @abstractmethod
    async def search(
        self,
        *,
        place_name: str | None,
        center: Coordinates,
        radius: SearchRadius,
        categories: tuple[str, ...],
    ) -> list[FacilityCandidate]:
        """Find nearby facility candidates around the center coordinates."""
