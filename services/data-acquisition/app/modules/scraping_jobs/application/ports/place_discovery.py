"""Port for running destination (place) discovery across GN divisions."""

from abc import ABC, abstractmethod


class PlaceDiscoveryPort(ABC):
    """Discovers and persists places for one GN division via the discovery module's application API."""

    @abstractmethod
    async def discover_places(self, gn_identifier: str) -> int:
        """Discovers and persists destinations inside `gn_identifier`. Returns the accepted count."""
