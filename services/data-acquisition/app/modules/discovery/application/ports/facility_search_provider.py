from abc import ABC, abstractmethod

from app.modules.discovery.domain.value_objects import Coordinates, FacilityCandidate, SearchRadius


class FacilitySearchProvider(ABC):
    @abstractmethod
    async def search(
        self,
        *,
        center: Coordinates,
        radius: SearchRadius,
        category_codes: tuple[str, ...],
    ) -> list[FacilityCandidate]:
        """Find nearby facility candidates around the center coordinates."""
