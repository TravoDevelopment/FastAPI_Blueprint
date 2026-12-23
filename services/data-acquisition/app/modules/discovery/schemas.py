"""HTTP models for unverified, non-persisted Discovery previews."""

from typing import Literal

from platform_kit.http.pagination import CamelModel
from pydantic import Field, FiniteFloat

from app.modules.discovery.application.ports import GnDivisionGroupSummary
from app.modules.discovery.application.use_cases import AreaDiscoveryResult, DestinationDiscoveryResult
from app.modules.discovery.domain.value_objects import (
    Coordinates,
    DestinationCandidate,
    FacilityCandidate,
    GNSuggestion,
    NearbyFacility,
)


class DestinationDiscoveryRequest(CamelModel):
    gn_identifier: str = Field(min_length=1, description="Identifier of the GN division to search.")
    category_codes: list[str] = Field(default_factory=list, description="Destination category filters.")
    persist: bool = Field(default=False, description="When true, register discovered candidates in Source Registry.")


class FacilityDiscoveryRequest(CamelModel):
    latitude: FiniteFloat = Field(ge=-90, le=90, description="Center latitude in decimal degrees.")
    longitude: FiniteFloat = Field(ge=-180, le=180, description="Center longitude in decimal degrees.")
    radius_meters: int = Field(default=1000, ge=1, le=50000, description="Straight-line search radius in meters.")
    category_codes: list[str] = Field(default_factory=list, description="Facility category filters.")


class AreaDiscoveryRequest(CamelModel):
    gn_identifier: str = Field(min_length=1, description="Identifier of the GN division to search.")
    destination_category_codes: list[str] = Field(default_factory=list, description="Destination category filters.")
    facility_category_codes: list[str] = Field(default_factory=list, description="Facility category filters.")
    radius_meters: int = Field(default=1000, ge=1, le=50000, description="Facility search radius per destination.")
    persist: bool = Field(default=False, description="When true, register discovered destinations and facilities.")


class CoordinatesResponse(CamelModel):
    latitude: float
    longitude: float

    @classmethod
    def from_coordinates(cls, coordinates: Coordinates) -> "CoordinatesResponse":
        return cls(latitude=coordinates.latitude, longitude=coordinates.longitude)


class DestinationCandidateResponse(CamelModel):
    name: str
    coordinates: CoordinatesResponse
    category_codes: list[str]
    description: dict[str, str]
    source_urls: list[str]
    youtube_urls: list[str] = Field(default_factory=list)
    image_urls: list[str] = Field(default_factory=list)
    verification_status: Literal["unverified"] = "unverified"

    @classmethod
    def from_candidate(cls, candidate: DestinationCandidate) -> "DestinationCandidateResponse":
        return cls(
            name=candidate.name,
            coordinates=CoordinatesResponse.from_coordinates(candidate.coordinates),
            category_codes=list(candidate.category_codes),
            description=candidate.description,
            source_urls=list(candidate.source_urls),
            youtube_urls=list(candidate.youtube_urls),
            image_urls=list(candidate.image_urls),
        )


class DestinationDiscoveryResponse(CamelModel):
    candidates: list[DestinationCandidateResponse]
    rejected_count: int
    persisted: bool = False

    @classmethod
    def from_result(cls, result: DestinationDiscoveryResult) -> "DestinationDiscoveryResponse":
        return cls(
            candidates=[DestinationCandidateResponse.from_candidate(candidate) for candidate in result.candidates],
            rejected_count=result.rejected_count,
            persisted=result.persisted,
        )


class FacilityCandidateResponse(CamelModel):
    name: str
    coordinates: CoordinatesResponse
    category_codes: list[str]
    details: str
    source_urls: list[str]
    verification_status: Literal["unverified"] = "unverified"

    @classmethod
    def from_candidate(cls, candidate: FacilityCandidate) -> "FacilityCandidateResponse":
        return cls(
            name=candidate.name,
            coordinates=CoordinatesResponse.from_coordinates(candidate.coordinates),
            category_codes=list(candidate.category_codes),
            details=candidate.details,
            source_urls=list(candidate.source_urls),
        )


class NearbyFacilityResponse(CamelModel):
    facility: FacilityCandidateResponse
    distance_meters: float

    @classmethod
    def from_nearby(cls, nearby: NearbyFacility) -> "NearbyFacilityResponse":
        return cls(
            facility=FacilityCandidateResponse.from_candidate(nearby.facility),
            distance_meters=nearby.distance_meters,
        )


class FacilityDiscoveryResponse(CamelModel):
    facilities: list[NearbyFacilityResponse]
    persisted: Literal[False] = False


class AreaDiscoveryResponse(CamelModel):
    destinations: list[DestinationCandidateResponse]
    nearby_by_destination: list[list[NearbyFacilityResponse]]
    rejected_count: int
    persisted: bool = False

    @classmethod
    def from_result(cls, result: AreaDiscoveryResult) -> "AreaDiscoveryResponse":
        return cls(
            destinations=[DestinationCandidateResponse.from_candidate(x) for x in result.destinations.candidates],
            nearby_by_destination=[
                [NearbyFacilityResponse.from_nearby(nearby) for nearby in group]
                for group in result.nearby_by_destination
            ],
            rejected_count=result.destinations.rejected_count,
            persisted=result.persisted,
        )


class GNSuggestionResponse(CamelModel):
    gn_identifier: str
    name: str
    dsd: str
    district: str

    @classmethod
    def from_suggestion(cls, suggestion: GNSuggestion) -> "GNSuggestionResponse":
        return cls(
            gn_identifier=suggestion.gn_identifier,
            name=suggestion.name,
            dsd=suggestion.dsd,
            district=suggestion.district,
        )


class GNSuggestionListResponse(CamelModel):
    results: list[GNSuggestionResponse]


class GnDivisionGroupResponse(CamelModel):
    group_index: int
    group_name: str
    division_count: int
    gn_identifiers: list[str]
    sample_names: list[str]
    districts: list[str]

    @classmethod
    def from_summary(cls, summary: GnDivisionGroupSummary) -> "GnDivisionGroupResponse":
        return cls(
            group_index=summary.group_index,
            group_name=summary.group_name,
            division_count=summary.division_count,
            gn_identifiers=list(summary.gn_identifiers),
            sample_names=list(summary.sample_names),
            districts=list(summary.districts),
        )


class GnDivisionGroupListResponse(CamelModel):
    groups: list[GnDivisionGroupResponse]
    total_divisions: int
