from uuid import UUID

from app.modules.discovery.application.ports import RegistryGateway
from app.modules.discovery.domain.value_objects import (
    DESTINATION_CATEGORY_CODES,
    FACILITY_CATEGORY_CODES,
    DestinationCandidate,
    NearbyFacility,
)
from app.modules.source_registry.public import (
    AddSourceReferenceCommand,
    CategoryType,
    LinkFacilityCommand,
    RegisterDestinationCommand,
    RegisterFacilityCommand,
    SourceRegistryUseCases,
)


class SourceRegistryGateway(RegistryGateway):
    """Bridge Discovery candidates into Source Registry via its public application API."""

    def __init__(self, source_registry: SourceRegistryUseCases) -> None:
        self.source_registry = source_registry

    async def register_destination(self, candidate: DestinationCandidate, *, gn_identifier: str) -> UUID:
        valid_codes = tuple(
            code.strip().upper()
            for code in candidate.category_codes
            if code.strip().upper() in DESTINATION_CATEGORY_CODES
        )
        category_ids = await self.source_registry.resolve_category_ids(
            valid_codes,
            expected=CategoryType.DESTINATION,
        )
        destination = await self.source_registry.ensure_destination(
            RegisterDestinationCommand(
                name=candidate.name,
                gn_identifier=gn_identifier,
                latitude=candidate.coordinates.latitude,
                longitude=candidate.coordinates.longitude,
                category_ids=category_ids,
                description=candidate.description,
                youtube_urls=candidate.youtube_urls,
                image_urls=candidate.image_urls,
                payload={
                    "name": candidate.name,
                    "gn_identifier": gn_identifier,
                    "latitude": candidate.coordinates.latitude,
                    "longitude": candidate.coordinates.longitude,
                    "category_codes": list(candidate.category_codes),
                    "description": dict(candidate.description),
                    "source_urls": list(candidate.source_urls),
                },
            )
        )
        for url in candidate.source_urls:
            await self.source_registry.ensure_source_reference(
                AddSourceReferenceCommand(url=url, destination_id=destination.id)
            )
        return destination.id

    async def register_facility(self, *, destination_id: UUID, nearby: NearbyFacility) -> UUID:
        facility_candidate = nearby.facility
        valid_codes = tuple(
            code.strip().upper()
            for code in facility_candidate.category_codes
            if code.strip().upper() in FACILITY_CATEGORY_CODES
        )
        category_ids = await self.source_registry.resolve_category_ids(
            valid_codes,
            expected=CategoryType.FACILITY,
        )
        facility = await self.source_registry.ensure_facility(
            RegisterFacilityCommand(
                name=facility_candidate.name,
                latitude=facility_candidate.coordinates.latitude,
                longitude=facility_candidate.coordinates.longitude,
                category_ids=category_ids,
                details={"summary": facility_candidate.details} if facility_candidate.details else {},
                payload={
                    "name": facility_candidate.name,
                    "latitude": facility_candidate.coordinates.latitude,
                    "longitude": facility_candidate.coordinates.longitude,
                    "category_codes": list(facility_candidate.category_codes),
                    "details": facility_candidate.details,
                    "source_urls": list(facility_candidate.source_urls),
                },
            )
        )
        await self.source_registry.ensure_facility_link(
            LinkFacilityCommand(
                destination_id=destination_id,
                facility_id=facility.id,
                distance_meters=nearby.distance_meters,
            )
        )
        for url in facility_candidate.source_urls:
            await self.source_registry.ensure_source_reference(
                AddSourceReferenceCommand(url=url, facility_id=facility.id)
            )
        return facility.id
