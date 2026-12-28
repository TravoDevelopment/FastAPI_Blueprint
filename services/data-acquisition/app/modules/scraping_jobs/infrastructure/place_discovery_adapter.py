"""Bridge from scraping-jobs to the discovery module's place discovery use case."""

from app.modules.discovery.public import DiscoverDestinationsCommand, DiscoveryUseCases
from app.modules.scraping_jobs.application.ports import PlaceDiscoveryPort


class DiscoveryPlaceDiscoveryAdapter(PlaceDiscoveryPort):
    """Runs `DiscoveryUseCases.discover_destinations(..., persist=True)` for one GN division."""

    def __init__(self, discovery: DiscoveryUseCases) -> None:
        self.discovery = discovery

    async def discover_places(self, gn_identifier: str) -> int:
        result = await self.discovery.discover_destinations(
            DiscoverDestinationsCommand(gn_identifier=gn_identifier, persist=True)
        )
        return len(result.candidates)
