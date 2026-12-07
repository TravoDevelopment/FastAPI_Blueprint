"""Bridge from scraping-jobs to the source registry's public application API."""

from collections.abc import Sequence
from uuid import UUID

from app.modules.discovery.public import FACILITY_CATEGORY_CODES, NearbyFacility
from app.modules.scraping_jobs.application.ports import FacilityPersistencePort
from app.modules.scraping_jobs.domain.entities import ScrapingJob
from app.modules.source_registry.public import (
    AddSourceReferenceCommand,
    CategoryType,
    InvalidCategoryAssignment,
    LinkFacilityCommand,
    RegisterFacilityCommand,
    SourceRegistryUseCases,
)


class SourceRegistryFacilityPersistenceAdapter(FacilityPersistencePort):
    """Persists discovered facilities, destination links, and source references via SourceRegistryUseCases."""

    def __init__(self, source_registry: SourceRegistryUseCases) -> None:
        self.source_registry = source_registry

    async def persist_facilities(self, job: ScrapingJob, facilities: Sequence[NearbyFacility]) -> int:
        persisted = 0
        for nearby in facilities:
            candidate = nearby.facility
            category_ids = await self._resolve_category_ids(job, candidate.category_codes)
            facility = await self.source_registry.ensure_facility(
                RegisterFacilityCommand(
                    name=candidate.name,
                    latitude=candidate.coordinates.latitude,
                    longitude=candidate.coordinates.longitude,
                    category_ids=category_ids,
                    details={"summary": candidate.details} if candidate.details else {},
                )
            )
            await self.source_registry.ensure_facility_link(
                LinkFacilityCommand(
                    destination_id=job.destination_id,
                    facility_id=facility.id,
                    distance_meters=nearby.distance_meters,
                )
            )
            for url in candidate.source_urls:
                await self.source_registry.ensure_source_reference(
                    AddSourceReferenceCommand(url=url, facility_id=facility.id)
                )
            persisted += 1
        return persisted

    async def _resolve_category_ids(
        self,
        job: ScrapingJob,
        candidate_codes: Sequence[str],
    ) -> tuple[UUID, ...]:
        job_code = job.category_code.strip().upper()
        candidate_valid_codes = tuple(
            dict.fromkeys(
                code.strip().upper()
                for code in candidate_codes
                if code.strip().upper() in FACILITY_CATEGORY_CODES
            )
        )
        codes = tuple(dict.fromkeys(code for code in (job_code, *candidate_valid_codes) if code))
        if not codes:
            return ()
        try:
            return await self.source_registry.resolve_category_ids(
                codes,
                expected=CategoryType.FACILITY,
            )
        except InvalidCategoryAssignment:
            if not job_code or len(codes) == 1:
                raise
            return await self.source_registry.resolve_category_ids(
                (job_code,),
                expected=CategoryType.FACILITY,
            )
