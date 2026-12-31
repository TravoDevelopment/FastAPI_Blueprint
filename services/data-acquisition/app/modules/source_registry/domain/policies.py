"""
POLICIES: EVERY business rule of the source_registry module, in one file.

A policy is a CHECK: it answers "is this allowed?" and raises a domain error if not.
    - It never changes anything (changes are entity methods).
    - It never touches the database: a fact it needs (e.g. "is this name taken?") is passed in.

Who calls them: the entity methods (entities.py), as their first line. So every change of an
AcquisitionSource is checked, and a rule cannot be skipped.

    ensure_source_name_is_free(name, taken=True)   -> raises SourceNameTaken
    ensure_source_disabled(source)                 -> raises SourceMustBeDisabled if enabled
    ensure_source_enabled(source)                  -> raises SourceAlreadyEnabled if already enabled
    ensure_source_not_enabled(source)              -> raises SourceAlreadyDisabled if already disabled
    ensure_details_changed(source, ...)            -> raises SourceNotModified if nothing changed
"""

from collections.abc import Sequence
from types import EllipsisType
from typing import TYPE_CHECKING
from uuid import UUID

from app.modules.source_registry.domain.exceptions import (
    DestinationNotApprovedForFacility,
    DuplicateRegistryRecord,
    InvalidCategoryAssignment,
    InvalidCategoryHierarchy,
    InvalidFacilityLink,
    InvalidGnIdentifier,
    InvalidRecordState,
    InvalidSourceOwner,
    RecordNotReadyForAutoApproval,
    SourceAlreadyDisabled,
    SourceAlreadyEnabled,
    SourceMustBeDisabled,
    SourceNameTaken,
    SourceNotModified,
)
from app.modules.source_registry.domain.value_objects import (
    CategoryType,
    EmbeddingType,
    PlaceName,
    PropertyEmbeddingSpec,
    RecordStatus,
    SourceName,
    SourceUrlList,
)

if TYPE_CHECKING:  # type hints only: entities.py imports this file, so no runtime import back
    from app.modules.source_registry.domain.entities import AcquisitionSource, Destination, Facility


def ensure_source_name_is_free(name: SourceName | None, *, taken: bool) -> None:
    """The name must be unique (case-insensitive). The use case asks the repository and passes `taken`."""
    if taken and name is not None:
        raise SourceNameTaken(f"A source named {name.value!r} already exists")


def ensure_source_disabled(source: "AcquisitionSource") -> None:
    """The source must be disabled before it can be deleted."""
    if source.is_enabled:
        raise SourceMustBeDisabled("Disable the source before deleting it")


def ensure_source_enabled(source: "AcquisitionSource") -> None:
    """Idempotency guard: raise if the source is already enabled."""
    if source.is_enabled:
        raise SourceAlreadyEnabled("The source is already enabled")


def ensure_source_not_enabled(source: "AcquisitionSource") -> None:
    """Idempotency guard: raise if the source is already disabled."""
    if not source.is_enabled:
        raise SourceAlreadyDisabled("The source is already disabled")


def ensure_details_changed(
    source: "AcquisitionSource",
    *,
    name: SourceName | None,
    description_value: str | None | EllipsisType,  # `...` means "not supplied by the caller"
    urls: SourceUrlList | None,
) -> None:
    """Raises SourceNotModified when every supplied field is identical to the current state."""
    name_same = name is None or name.value == source.name.value
    desc_same = (
        description_value is ...  # caller did not supply
        or description_value == source.description.value
    )
    urls_same = urls is None or {u.value for u in urls.urls} == {u.value for u in source.source_urls.urls}
    if name_same and desc_same and urls_same:
        raise SourceNotModified("No fields were changed")


def ensure_can_approve(status: RecordStatus) -> None:
    """Only pending records can be approved."""
    if status is not RecordStatus.PENDING:
        raise InvalidRecordState("Only pending records can be approved")


def ensure_can_reject(status: RecordStatus) -> None:
    """Only pending records can be rejected."""
    if status is not RecordStatus.PENDING:
        raise InvalidRecordState("Only pending records can be rejected")


def ensure_can_archive(status: RecordStatus) -> None:
    """Only approved destinations can be archived."""
    if status is not RecordStatus.APPROVED:
        raise InvalidRecordState("Only approved destinations can be archived")


def ensure_can_update(status: RecordStatus) -> None:
    """Only pending records may be edited without a new review."""
    if status is not RecordStatus.PENDING:
        raise InvalidRecordState("Only pending records may be edited without a new review")


def ensure_category_assignments(
    requested_ids: Sequence[UUID],
    found_types: dict[UUID, CategoryType],
    *,
    expected: CategoryType,
) -> None:
    """Every requested category ID must exist, be active, and match the expected type."""
    if any(found_types.get(category_id) is not expected for category_id in requested_ids):
        raise InvalidCategoryAssignment("Unknown category or wrong category type")


def ensure_valid_distance(distance_meters: float) -> None:
    """Facility distance must be finite and non-negative."""
    if not 0 <= distance_meters < float("inf"):
        raise InvalidFacilityLink("Distance must be finite and non-negative")


def ensure_gn_identifier_present(value: str) -> None:
    """GN division identifier is required."""
    if not value.strip():
        raise InvalidGnIdentifier("GN identifier is required")


def ensure_exactly_one_source_owner(*, destination_id: UUID | None, facility_id: UUID | None) -> None:
    """A source reference must belong to exactly one destination or facility."""
    if (destination_id is None) == (facility_id is None):
        raise InvalidSourceOwner("Source must belong to exactly one destination or facility")


def ensure_destination_is_unique(name: PlaceName, *, taken: bool) -> None:
    """A destination name must be unique within a GN division."""
    if taken:
        raise DuplicateRegistryRecord(f"Destination {name.value!r} already exists in this GN division")


def ensure_facility_is_unique(name: PlaceName, *, taken: bool) -> None:
    """A facility name must be unique at its coordinates."""
    if taken:
        raise DuplicateRegistryRecord(f"Facility {name.value!r} already exists at these coordinates")


def ensure_valid_category_parent(
    *,
    category_id: UUID,
    parent_id: UUID,
    parent_type: CategoryType,
    child_type: CategoryType,
    ancestor_ids: set[UUID] | frozenset[UUID] = frozenset(),
) -> None:
    """A category cannot be its own parent, must match its parent's type, and cannot form a cycle."""
    if category_id == parent_id:
        raise InvalidCategoryHierarchy("A category cannot be its own parent")
    if parent_type is not child_type:
        raise InvalidCategoryHierarchy(
            f"Parent category type {parent_type.value!r} is incompatible with {child_type.value!r}"
        )
    if category_id in ancestor_ids:
        raise InvalidCategoryHierarchy("Assigning this parent would create a circular category hierarchy")


def ensure_destination_ready_for_auto_approval(destination: "Destination", *, has_sources: bool) -> None:
    """Verify a pending destination satisfies DOS automated approval eligibility."""
    if destination.status is not RecordStatus.PENDING:
        raise RecordNotReadyForAutoApproval("Destination must be pending for auto-approval")
    if not destination.gn_identifier.strip():
        raise RecordNotReadyForAutoApproval("Destination must have a GN identifier")
    if not has_sources:
        raise RecordNotReadyForAutoApproval("Destination must have at least one source reference")


def ensure_facility_ready_for_auto_approval(facility: "Facility", *, has_approved_destination: bool) -> None:
    """Verify a pending facility is linked to an approved destination before auto-approval."""
    if facility.status is not RecordStatus.PENDING:
        raise RecordNotReadyForAutoApproval("Facility must be pending for auto-approval")
    if not has_approved_destination:
        raise DestinationNotApprovedForFacility(
            "Facility cannot be auto-approved before a linked destination is approved"
        )


def build_destination_embedding_specs(
    destination: "Destination",
    *,
    category_names: Sequence[str] = (),
) -> list[PropertyEmbeddingSpec]:
    """Classify destination properties into typed embedding specs."""
    specs = [
        PropertyEmbeddingSpec(
            property_name="name",
            embedding_type=EmbeddingType.DESTINATION_NAME,
            text_input=destination.name.value,
        )
    ]
    desc_parts = [f"{k}: {v}" for k, v in destination.description.items() if str(v).strip()]
    if desc_parts:
        specs.append(
            PropertyEmbeddingSpec(
                property_name="description",
                embedding_type=EmbeddingType.DESTINATION_DESCRIPTION,
                text_input="\n".join(desc_parts),
            )
        )
    cleaned_cats = [c.strip() for c in category_names if c.strip()]
    if cleaned_cats:
        specs.append(
            PropertyEmbeddingSpec(
                property_name="categories",
                embedding_type=EmbeddingType.DESTINATION_CATEGORY,
                text_input=", ".join(cleaned_cats),
            )
        )
    return specs


def build_facility_embedding_specs(
    facility: "Facility",
    *,
    category_names: Sequence[str] = (),
) -> list[PropertyEmbeddingSpec]:
    """Classify facility properties and attributes into typed embedding specs."""
    specs = [
        PropertyEmbeddingSpec(
            property_name="name",
            embedding_type=EmbeddingType.FACILITY_NAME,
            text_input=facility.name.value,
        )
    ]
    summary = str(facility.details.get("summary", "")).strip()
    if summary:
        specs.append(
            PropertyEmbeddingSpec(
                property_name="description",
                embedding_type=EmbeddingType.FACILITY_DESCRIPTION,
                text_input=summary,
            )
        )
    for key, value in facility.details.items():
        if key == "summary":
            continue
        cleaned_val = str(value).strip()
        if cleaned_val:
            specs.append(
                PropertyEmbeddingSpec(
                    property_name=f"details.{key}",
                    embedding_type=EmbeddingType.FACILITY_ATTRIBUTE,
                    text_input=f"{key}: {cleaned_val}",
                )
            )
    cleaned_cats = [c.strip() for c in category_names if c.strip()]
    if cleaned_cats and not summary:
        specs.append(
            PropertyEmbeddingSpec(
                property_name="categories",
                embedding_type=EmbeddingType.FACILITY_ATTRIBUTE,
                text_input=", ".join(cleaned_cats),
            )
        )
    return specs
