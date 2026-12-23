from abc import ABC, abstractmethod

from app.modules.discovery.domain.value_objects import DestinationCandidate, GNBoundary


class DestinationSearchProvider(ABC):
    @abstractmethod
    async def search(
        self,
        *,
        boundary: GNBoundary,
        category_codes: tuple[str, ...],
    ) -> list[DestinationCandidate]:
        """Return unverified candidates without persisting them."""
