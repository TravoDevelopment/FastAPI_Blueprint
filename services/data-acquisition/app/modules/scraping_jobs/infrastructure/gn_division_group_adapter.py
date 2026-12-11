"""Bridge from scraping-jobs to the discovery module's GN division group listing."""

from app.modules.discovery.public import DiscoveryUseCases, GnDivisionGroupSummary
from app.modules.scraping_jobs.application.ports import GnDivisionGroupProvider


class DiscoveryGnDivisionGroupAdapter(GnDivisionGroupProvider):
    """Reads GN division groups via `DiscoveryUseCases.list_gn_division_groups`."""

    def __init__(self, discovery: DiscoveryUseCases) -> None:
        self.discovery = discovery

    async def list_groups(self) -> list[GnDivisionGroupSummary]:
        groups, _total = await self.discovery.list_gn_division_groups()
        return groups
