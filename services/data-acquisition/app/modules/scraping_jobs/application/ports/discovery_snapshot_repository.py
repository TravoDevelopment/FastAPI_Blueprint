"""Read port for the database discovery snapshot used to create child jobs."""

from abc import ABC, abstractmethod
from collections.abc import Sequence

from app.modules.scraping_jobs.domain.entities import DiscoverySnapshotItem


class DiscoverySnapshotRepository(ABC):
    """Reads (destination x facility category) pairs from the backend database."""

    @abstractmethod
    async def get_discovery_snapshot(
        self,
        *,
        gn_identifiers: Sequence[str] | None = None,
    ) -> Sequence[DiscoverySnapshotItem]:
        """Returns destinations (optionally filtered by GN area) crossed with active facility categories."""
