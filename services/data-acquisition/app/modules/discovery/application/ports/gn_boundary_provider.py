from abc import ABC, abstractmethod

from app.modules.discovery.domain.value_objects import GNBoundary, GNSelection


class GNBoundaryProvider(ABC):
    @abstractmethod
    async def get_boundary(self, selection: GNSelection) -> GNBoundary:
        """Fetch the official GN polygon or raise GNBoundaryNotFound."""
