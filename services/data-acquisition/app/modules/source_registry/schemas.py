"""
HTTP SCHEMAS (Pydantic): the JSON the API accepts and returns.

They check only the SHAPE of the JSON (types, required fields, maximum lengths) and use camelCase on the
wire (`isEnabled`, `sourceUrls`, `createdAt`). The business rules (name uniqueness, URL validation,
hostname boundary, disable-before-delete) stay in the domain, so they hold for every caller.

    POST /v1/sources/   body:  {"name": "Tourism Website A", "sourceUrls": ["https://example.com/p1"]}
    PATCH /v1/sources/{id}:    {"name": "New Name"}           <- send only what changes
    Response:          {"id": "...", "name": "Tourism Website A", "isEnabled": false, ...}
"""

from datetime import datetime
from typing import Any
from uuid import UUID

from platform_kit.http.pagination import CamelModel, PageInfo
from pydantic import Field, field_validator
from pydantic.json_schema import SkipJsonSchema

from app.modules.source_registry.application.ports import (
    CategoryRecord,
    FacilityCategorySnapshotRecord,
    LinkedFacilityRecord,
)
from app.modules.source_registry.domain.entities import (
    AcquisitionSource,
    Destination,
    DestinationFacility,
    Facility,
    SourceReference,
)
from app.modules.source_registry.domain.value_objects import (
    DESCRIPTION_MAX_LENGTH,
    NAME_MAX_LENGTH,
    URL_MAX_COUNT,
    CategoryType,
    RecordStatus,
    VerificationStatus,
)


class SourceCreate(CamelModel):
    """Body of POST /v1/sources/."""

    name: str = Field(..., min_length=1, max_length=NAME_MAX_LENGTH, examples=["Tourism Website A"])
    description: str | None = Field(None, max_length=DESCRIPTION_MAX_LENGTH, examples=["Sri Lankan attractions"])
    source_urls: list[str] = Field(
        ..., min_length=1, max_length=URL_MAX_COUNT, examples=[["https://example.com/places/sigiriya"]]
    )


class SourceUpdate(CamelModel):
    """Body of PATCH /v1/sources/{id}: every field is optional; omit to leave unchanged."""

    name: str | SkipJsonSchema[None] = Field(default_factory=lambda: None, min_length=1, max_length=NAME_MAX_LENGTH)
    description: str | None = Field(None, max_length=DESCRIPTION_MAX_LENGTH)
    source_urls: list[str] | SkipJsonSchema[None] = Field(
        default_factory=lambda: None, min_length=1, max_length=URL_MAX_COUNT
    )

    @field_validator("name", "source_urls", mode="before")
    @classmethod
    def reject_explicit_null(cls, value: object) -> object:
        if value is None:
            raise ValueError("Omit this field to leave it unchanged; null is not allowed")
        return value


class SourceResponse(CamelModel):
    """One AcquisitionSource as the API returns it."""

    id: UUID
    name: str
    description: str | None
    is_enabled: bool
    source_urls: list[str]
    created_by: UUID
    updated_by: UUID
    created_at: datetime | None
    updated_at: datetime | None

    @classmethod
    def from_entity(cls, source: AcquisitionSource) -> "SourceResponse":
        """Entity -> JSON: the only place that decides which fields are exposed."""
        return cls(
            id=source.id,
            name=source.name.value,
            description=source.description.value,
            is_enabled=source.is_enabled,
            source_urls=[u.value for u in source.source_urls],
            created_by=source.created_by,
            updated_by=source.updated_by,
            created_at=source.created_at,
            updated_at=source.updated_at,
        )


class SourceList(CamelModel):
    """GET /v1/sources/: one page plus paging info (page, pageSize, totalCount)."""

    sources: list[SourceResponse]
    page_info: PageInfo


class DestinationCreate(CamelModel):
    name: str = Field(..., min_length=1, max_length=160)
    gn_identifier: str = Field(..., min_length=1, max_length=100)
    latitude: float
    longitude: float
    category_ids: list[UUID]
    description: dict[str, str] = Field(default_factory=dict)
    youtube_urls: list[str] = Field(default_factory=list)
    image_urls: list[str] = Field(default_factory=list)

    @field_validator("description", mode="before")
    @classmethod
    def _normalize_description(cls, value: object) -> dict[str, str]:
        if value is None:
            return {}
        if isinstance(value, str):
            stripped = value.strip()
            return {"overview": stripped} if stripped else {}
        if isinstance(value, dict):
            return {
                str(k).strip(): str(v).strip()
                for k, v in value.items()
                if str(k).strip() and v is not None and str(v).strip()
            }
        raise ValueError("description must be a JSON object or string")


class DestinationResponse(CamelModel):
    id: UUID
    name: str
    gn_identifier: str
    latitude: float
    longitude: float
    category_ids: list[UUID]
    description: dict[str, str]
    youtube_urls: list[str] = Field(default_factory=list)
    image_urls: list[str] = Field(default_factory=list)
    status: RecordStatus
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime | None
    updated_at: datetime | None

    @classmethod
    def from_entity(cls, destination: Destination) -> "DestinationResponse":
        return cls(
            id=destination.id,
            name=destination.name.value,
            gn_identifier=destination.gn_identifier,
            latitude=destination.coordinates.latitude,
            longitude=destination.coordinates.longitude,
            category_ids=list(destination.category_ids),
            description=destination.description,
            youtube_urls=list(destination.youtube_urls),
            image_urls=list(destination.image_urls),
            status=destination.status,
            payload=dict(destination.payload),
            created_at=destination.created_at,
            updated_at=destination.updated_at,
        )


class FacilityCreate(CamelModel):
    name: str = Field(..., min_length=1, max_length=160)
    latitude: float
    longitude: float
    category_ids: list[UUID]
    details: dict[str, str] = Field(default_factory=dict)


class FacilityResponse(CamelModel):
    id: UUID
    name: str
    latitude: float
    longitude: float
    category_ids: list[UUID]
    details: dict[str, str]
    status: RecordStatus
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime | None
    updated_at: datetime | None

    @classmethod
    def from_entity(cls, facility: Facility) -> "FacilityResponse":
        return cls(
            id=facility.id,
            name=facility.name.value,
            latitude=facility.coordinates.latitude,
            longitude=facility.coordinates.longitude,
            category_ids=list(facility.category_ids),
            details=dict(facility.details),
            status=facility.status,
            payload=dict(facility.payload),
            created_at=facility.created_at,
            updated_at=facility.updated_at,
        )


class AutoApprovalRequest(CamelModel):
    limit: int = Field(default=100, ge=1, le=500)


class AutoApprovalResponse(CamelModel):
    destinations_approved: int
    facilities_approved: int
    skipped: int


class ReindexAcceptedResponse(CamelModel):
    record_id: UUID
    status: str = "queued"


class LinkFacilityRequest(CamelModel):
    facility_id: UUID
    distance_meters: float
    distance_type: str = "haversine"


class DestinationFacilityResponse(CamelModel):
    destination_id: UUID
    facility_id: UUID
    distance_meters: float
    distance_type: str

    @classmethod
    def from_entity(cls, link: DestinationFacility) -> "DestinationFacilityResponse":
        return cls(
            destination_id=link.destination_id,
            facility_id=link.facility_id,
            distance_meters=link.distance_meters,
            distance_type=link.distance_type,
        )


class SourceReferenceCreate(CamelModel):
    url: str = Field(..., min_length=1, max_length=2048)
    destination_id: UUID | None = None
    facility_id: UUID | None = None


class SourceReferenceResponse(CamelModel):
    id: UUID
    url: str
    destination_id: UUID | None
    facility_id: UUID | None
    collected_at: datetime
    verification_status: VerificationStatus

    @classmethod
    def from_entity(cls, source: SourceReference) -> "SourceReferenceResponse":
        return cls(
            id=source.id,
            url=source.url.value,
            destination_id=source.destination_id,
            facility_id=source.facility_id,
            collected_at=source.collected_at,
            verification_status=source.verification_status,
        )


class DestinationList(CamelModel):
    destinations: list[DestinationResponse]
    page_info: PageInfo


class FacilityList(CamelModel):
    facilities: list[FacilityResponse]
    page_info: PageInfo


class CategoryCreate(CamelModel):
    code: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=2, max_length=160)
    type: CategoryType
    is_active: bool = True
    parent_category_id: UUID | None = None


class CategoryResponse(CamelModel):
    id: UUID
    code: str
    name: str
    type: CategoryType
    is_active: bool
    parent_category_id: UUID | None = None
    children: list["CategoryResponse"] = Field(default_factory=list)

    @classmethod
    def from_record(
        cls,
        record: CategoryRecord,
        *,
        children: list["CategoryResponse"] | None = None,
    ) -> "CategoryResponse":
        return cls(
            id=record.id,
            code=record.code,
            name=record.name,
            type=record.type,
            is_active=record.is_active,
            parent_category_id=record.parent_category_id,
            children=children or [],
        )


class CategoryList(CamelModel):
    categories: list[CategoryResponse]

    @classmethod
    def from_tree(cls, records: list[CategoryRecord]) -> "CategoryList":
        children_by_parent: dict[UUID | None, list[CategoryRecord]] = {}
        record_ids = {r.id for r in records}
        for record in records:
            parent_key = record.parent_category_id if record.parent_category_id in record_ids else None
            children_by_parent.setdefault(parent_key, []).append(record)

        def _build(record: CategoryRecord) -> CategoryResponse:
            child_nodes = [_build(child) for child in children_by_parent.get(record.id, [])]
            return CategoryResponse.from_record(record, children=child_nodes)

        return cls(categories=[_build(root) for root in children_by_parent.get(None, [])])


class FacilityCategorySnapshotItem(CamelModel):
    """One destination paired with one facility-type category in the read-only snapshot."""

    destination_id: UUID
    destination_name: str
    facility_category_id: UUID
    facility_category_name: str

    @classmethod
    def from_record(cls, record: FacilityCategorySnapshotRecord) -> "FacilityCategorySnapshotItem":
        return cls(
            destination_id=record.destination_id,
            destination_name=record.destination_name,
            facility_category_id=record.facility_category_id,
            facility_category_name=record.facility_category_name,
        )


class FacilityCategorySnapshotList(CamelModel):
    snapshots: list[FacilityCategorySnapshotItem]
    total_count: int


class LinkedFacilityResponse(CamelModel):
    facility: FacilityResponse
    distance_meters: float
    distance_type: str

    @classmethod
    def from_record(cls, record: LinkedFacilityRecord) -> "LinkedFacilityResponse":
        return cls(
            facility=FacilityResponse.from_entity(record.facility),
            distance_meters=record.distance_meters,
            distance_type=record.distance_type,
        )


class DestinationFacilityList(CamelModel):
    facilities: list[LinkedFacilityResponse]


class SourceReferenceList(CamelModel):
    source_references: list[SourceReferenceResponse]
