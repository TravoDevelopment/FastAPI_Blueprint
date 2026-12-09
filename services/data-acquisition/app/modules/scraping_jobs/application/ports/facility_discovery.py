"""Ports for executing one child job's facility discovery and persisting its results."""

from abc import ABC, abstractmethod
from collections.abc import Sequence

from app.modules.discovery.public import NearbyFacility
from app.modules.scraping_jobs.domain.entities import ScrapingJob


class FacilityDiscoveryPort(ABC):
    """Runs facility discovery for one child job via the discovery module's application API."""

    @abstractmethod
    async def discover_facilities(self, job: ScrapingJob) -> Sequence[NearbyFacility]:
        """Returns screened nearby facilities for the job's destination and category."""


class TransientFacilityPersistenceError(RuntimeError):
    """A persistence failure that may succeed on the next attempt (connection loss, timeout)."""


class FacilityConstraintViolation(RuntimeError):
    """A database constraint violation that will not succeed on retry."""


class FacilityPersistencePort(ABC):
    """Persists discovered facilities via the source registry's public application API."""

    @abstractmethod
    async def persist_facilities(self, job: ScrapingJob, facilities: Sequence[NearbyFacility]) -> int:
        """Stores facilities, their destination links, and source references. Returns the persisted count."""
