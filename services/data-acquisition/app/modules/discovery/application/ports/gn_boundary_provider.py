from abc import ABC, abstractmethod

from app.modules.discovery.domain.value_objects import GNBoundary, GNSelection, GNSuggestion


class GNBoundaryProvider(ABC):
    @abstractmethod
    async def get_boundary(self, selection: GNSelection) -> GNBoundary:
        """Fetch the official GN polygon or raise GNBoundaryNotFound."""

    async def search_divisions(self, query: str, *, limit: int = 15) -> list[GNSuggestion]:
        """Search GN divisions matching a name or code prefix/substring."""
        del query, limit
        return []
