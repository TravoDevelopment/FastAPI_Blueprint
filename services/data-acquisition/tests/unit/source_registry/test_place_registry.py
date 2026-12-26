from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.modules.source_registry.application.use_cases import (
    AddSourceReferenceCommand,
    CreateCategoryCommand,
    LinkFacilityCommand,
    RegisterDestinationCommand,
    RegisterFacilityCommand,
    SourceRegistryUseCases,
)
from app.modules.source_registry.domain.entities import (
    Category,
    Destination,
    DestinationFacility,
    Facility,
    SourceReference,
)
from app.modules.source_registry.domain.events import DestinationApproved, FacilityApproved
from app.modules.source_registry.domain.exceptions import (
    CategoryNotFound,
    DuplicateRegistryRecord,
    InvalidCategoryAssignment,
    InvalidCategoryHierarchy,
    InvalidCoordinates,
    InvalidFacilityLink,
    InvalidGnIdentifier,
    InvalidPlaceName,
    InvalidRecordState,
    InvalidSourceOwner,
    InvalidSourceUrl,
    RegistryRecordNotFound,
)
from app.modules.source_registry.domain.value_objects import (
    CategoryType,
    Coordinates,
    PlaceName,
    RecordStatus,
    ReferenceUrl,
    VerificationStatus,
)
from tests.unit.source_registry.fakes import FakeEventPublisher, FakeSourceRegistryRepository

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)


def test_place_value_objects_validate_inputs() -> None:
    assert PlaceName("  Ella   Rock  ").value == "Ella Rock"
    with pytest.raises(InvalidPlaceName):
        PlaceName("A")
    with pytest.raises(InvalidCoordinates):
        Coordinates(91.0, 80.0)
    with pytest.raises(InvalidCoordinates):
        Coordinates(6.85, 181.0)
    assert ReferenceUrl("  https://example.com/ella  ").value == "https://example.com/ella"
    with pytest.raises(InvalidSourceUrl):
        ReferenceUrl("ftp://example.com/ella")


def test_destination_and_facility_lifecycle_transitions() -> None:
    dest = Destination.create(
        name=PlaceName("Ella Rock"),
        gn_identifier="GN-123",
        coordinates=Coordinates(6.85, 81.05),
        category_ids=(),
        description="Hiking",
        at=NOW,
    )
    assert dest.status is RecordStatus.PENDING
    with pytest.raises(InvalidRecordState):
        dest.archive(at=NOW)

    dest.approve(at=NOW)
    assert dest.status.value == RecordStatus.APPROVED
    assert any(isinstance(e, DestinationApproved) for e in dest.pull_events())
    with pytest.raises(InvalidRecordState):
        dest.update(name=PlaceName("Ella Rock 2"), coordinates=Coordinates(6.85, 81.05), description="x", at=NOW)
    dest.archive(at=NOW)
    assert dest.status.value == RecordStatus.ARCHIVED

    with pytest.raises(InvalidGnIdentifier):
        Destination.create(
            name=PlaceName("Ella Rock"),
            gn_identifier="   ",
            coordinates=Coordinates(6.85, 81.05),
            category_ids=(),
            description="",
            at=NOW,
        )

    facility = Facility.create(
        name=PlaceName("Trail Parking"),
        coordinates=Coordinates(6.851, 81.051),
        category_ids=(),
        details={"spaces": "20"},
        at=NOW,
    )
    facility.approve(at=NOW)
    assert facility.status is RecordStatus.APPROVED
    assert any(isinstance(e, FacilityApproved) for e in facility.pull_events())


def test_destination_facility_and_source_reference_invariants() -> None:
    link = DestinationFacility.create(destination_id=uuid4(), facility_id=uuid4(), distance_meters=120.5)
    assert link.distance_meters == 120.5
    with pytest.raises(InvalidFacilityLink):
        DestinationFacility.create(destination_id=uuid4(), facility_id=uuid4(), distance_meters=-1)

    ref = SourceReference.create(url=ReferenceUrl("https://example.com/ella"), destination_id=uuid4(), at=NOW)
    assert ref.verification_status is VerificationStatus.PENDING
    ref.mark_verified()
    assert ref.verification_status.value == VerificationStatus.VERIFIED

    with pytest.raises(InvalidSourceOwner):
        SourceReference.create(url=ReferenceUrl("https://example.com"), at=NOW)
    with pytest.raises(InvalidSourceOwner):
        SourceReference.create(
            url=ReferenceUrl("https://example.com"),
            destination_id=uuid4(),
            facility_id=uuid4(),
            at=NOW,
        )


async def test_use_cases_register_link_approve_and_enforce_category_types() -> None:
    repo = FakeSourceRegistryRepository()
    events = FakeEventPublisher()
    use_cases = SourceRegistryUseCases(repository=repo, events=events, clock=lambda: NOW)

    dest_cat = uuid4()
    fac_cat = uuid4()
    repo.categories[dest_cat] = CategoryType.DESTINATION
    repo.categories[fac_cat] = CategoryType.FACILITY

    with pytest.raises(InvalidCategoryAssignment):
        await use_cases.register_destination(
            RegisterDestinationCommand(
                name="Ella Rock",
                gn_identifier="GN-123",
                latitude=6.85,
                longitude=81.05,
                category_ids=(fac_cat,),
            )
        )

    dest = await use_cases.register_destination(
        RegisterDestinationCommand(
            name="Ella Rock",
            gn_identifier="GN-123",
            latitude=6.85,
            longitude=81.05,
            category_ids=(dest_cat,),
            description="Hiking trail",
        )
    )
    facility = await use_cases.register_facility(
        RegisterFacilityCommand(
            name="Trail Parking",
            latitude=6.851,
            longitude=81.051,
            category_ids=(fac_cat,),
            details={"fee": "free"},
        )
    )
    link = await use_cases.link_facility(
        LinkFacilityCommand(destination_id=dest.id, facility_id=facility.id, distance_meters=150.0)
    )
    assert link.distance_meters == 150.0

    with pytest.raises(InvalidFacilityLink):
        await use_cases.link_facility(
            LinkFacilityCommand(destination_id=dest.id, facility_id=facility.id, distance_meters=150.0)
        )

    ref = await use_cases.add_source_reference(
        AddSourceReferenceCommand(url="https://example.com/ella", destination_id=dest.id)
    )
    assert ref.destination_id == dest.id

    approved_dest = await use_cases.approve_destination(dest.id)
    approved_fac = await use_cases.approve_facility(facility.id)
    assert approved_dest.status is RecordStatus.APPROVED
    assert approved_fac.status is RecordStatus.APPROVED
    assert [type(e) for e in events.scheduled] == [DestinationApproved, FacilityApproved]

    with pytest.raises(RegistryRecordNotFound):
        await use_cases.approve_destination(uuid4())

    with pytest.raises(DuplicateRegistryRecord):
        await use_cases.register_destination(
            RegisterDestinationCommand(
                name="  ella rock ",
                gn_identifier="GN-123",
                latitude=6.85,
                longitude=81.05,
                category_ids=(dest_cat,),
            )
        )
    with pytest.raises(DuplicateRegistryRecord):
        await use_cases.register_facility(
            RegisterFacilityCommand(
                name="trail parking",
                latitude=6.851,
                longitude=81.051,
                category_ids=(fac_cat,),
            )
        )
    with pytest.raises(DuplicateRegistryRecord):
        await use_cases.add_source_reference(
            AddSourceReferenceCommand(url="https://example.com/ella", destination_id=dest.id)
        )

    repo.category_codes["HIKING_TREKKING"] = (dest_cat, CategoryType.DESTINATION)
    repo.category_codes["PARKING_FACILITIES"] = (fac_cat, CategoryType.FACILITY)

    dest_page = await use_cases.list_destinations(
        status=RecordStatus.APPROVED, gn_identifier="GN-123", name_contains="ella", offset=0, limit=10
    )
    assert dest_page.total == 1
    assert (await use_cases.get_destination(dest.id)).id == dest.id

    fac_page = await use_cases.list_facilities(
        status=RecordStatus.APPROVED, name_contains="parking", offset=0, limit=10
    )
    assert fac_page.total == 1
    assert (await use_cases.get_facility(facility.id)).id == facility.id

    cats = await use_cases.list_categories(category_type=CategoryType.DESTINATION)
    assert [c.code for c in cats] == ["HIKING_TREKKING"]

    linked = await use_cases.list_destination_facilities(dest.id)
    assert len(linked) == 1
    assert linked[0].facility.id == facility.id
    assert linked[0].distance_meters == 150.0

    refs = await use_cases.list_source_references(destination_id=dest.id)
    assert len(refs) == 1
    assert refs[0].url.value == "https://example.com/ella"


async def test_category_hierarchy_creation_retrieval_and_validation() -> None:
    repo = FakeSourceRegistryRepository()
    use_cases = SourceRegistryUseCases(repo, FakeEventPublisher(), clock=lambda: NOW)

    # Create root categories
    root_dest = await use_cases.create_category(
        CreateCategoryCommand(code="NATURE", name="Nature", type=CategoryType.DESTINATION)
    )
    assert root_dest.parent_category_id is None

    root_fac = await use_cases.create_category(
        CreateCategoryCommand(code="LODGING", name="Lodging", type=CategoryType.FACILITY)
    )
    assert root_fac.parent_category_id is None

    # Create subcategory and nested subcategory
    sub_dest = await use_cases.create_category(
        CreateCategoryCommand(
            code="WATERFALLS",
            name="Waterfalls",
            type=CategoryType.DESTINATION,
            parent_category_id=root_dest.id,
        )
    )
    assert sub_dest.parent_category_id == root_dest.id

    leaf_dest = await use_cases.create_category(
        CreateCategoryCommand(
            code="CASCADE_WATERFALLS",
            name="Cascade Waterfalls",
            type=CategoryType.DESTINATION,
            parent_category_id=sub_dest.id,
        )
    )
    assert leaf_dest.parent_category_id == sub_dest.id

    # Retrieve by ID, roots, and direct children
    fetched = await use_cases.get_category(sub_dest.id)
    assert fetched == sub_dest

    roots = await use_cases.list_categories(roots_only=True)
    assert {c.id for c in roots} == {root_dest.id, root_fac.id}

    children = await use_cases.list_category_children(root_dest.id)
    assert [c.id for c in children] == [sub_dest.id]

    # Reject non-existent parent
    with pytest.raises(CategoryNotFound):
        await use_cases.create_category(
            CreateCategoryCommand(
                code="ORPHAN",
                name="Orphan",
                type=CategoryType.DESTINATION,
                parent_category_id=uuid4(),
            )
        )

    # Reject self-parenting
    self_id = uuid4()
    with pytest.raises(InvalidCategoryHierarchy):
        Category.create(
            category_id=self_id,
            code="SELF",
            name=PlaceName("Self Category"),
            category_type=CategoryType.DESTINATION,
            parent=Category(
                id=self_id,
                code="SELF",
                name="Self Category",
                type=CategoryType.DESTINATION,
                is_active=True,
                parent_category_id=None,
            ),
        )

    # Reject incompatible category types
    with pytest.raises(InvalidCategoryHierarchy):
        await use_cases.create_category(
            CreateCategoryCommand(
                code="BAD_TYPE",
                name="Bad Type",
                type=CategoryType.FACILITY,
                parent_category_id=root_dest.id,
            )
        )

    # Reject circular hierarchy (leaf_dest -> sub_dest -> root_dest; assigning root_dest's ID under leaf_dest)
    with pytest.raises(InvalidCategoryHierarchy):
        await use_cases.create_category(
            CreateCategoryCommand(
                category_id=root_dest.id,
                code="CYCLE",
                name="Cycle",
                type=CategoryType.DESTINATION,
                parent_category_id=leaf_dest.id,
            )
        )
