"""Bridge from scraping-jobs to the discovery module's public application API."""

from collections.abc import Sequence

from app.modules.discovery.public import (
    Coordinates,
    DiscoverFacilitiesCommand,
    DiscoveryUseCases,
    NearbyFacility,
)
from app.modules.scraping_jobs.application.ports import FacilityDiscoveryPort
from app.modules.scraping_jobs.domain.entities import ScrapingJob


class DiscoveryFacilityDiscoveryAdapter(FacilityDiscoveryPort):
    """Runs `DiscoveryUseCases.discover_facilities` (the same call the `/facilities` endpoint makes)."""

    def __init__(self, discovery: DiscoveryUseCases) -> None:
        self.discovery = discovery

    async def discover_facilities(self, job: ScrapingJob) -> Sequence[NearbyFacility]:
        return await self.discovery.discover_facilities(
            DiscoverFacilitiesCommand(
                center=Coordinates(latitude=job.latitude, longitude=job.longitude),
                radius_meters=job.radius_meters,
                category_codes=(job.category_code,) if job.category_code else (),
                place_name=job.place_name,
            )
        )
