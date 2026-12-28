from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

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
from app.modules.source_registry.infrastructure.persistence.models import CategoryModel
from app.modules.source_registry.infrastructure.persistence.sqlalchemy_source_registry_repository import (
    SqlAlchemySourceRegistryRepository,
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
        description={"overview": "Hiking"},
        at=NOW,
    )
    assert dest.status is RecordStatus.PENDING
    with pytest.raises(InvalidRecordState):
        dest.archive(at=NOW)

    dest.approve(at=NOW)
    assert dest.status.value == RecordStatus.APPROVED
    assert any(isinstance(e, DestinationApproved) for e in dest.pull_events())
    with pytest.raises(InvalidRecordState):
        dest.update(name=PlaceName("Ella Rock 2"), coordinates=Coordinates(6.85, 81.05), description={"overview": "x"}, at=NOW)
    dest.archive(at=NOW)
    assert dest.status.value == RecordStatus.ARCHIVED

    with pytest.raises(InvalidGnIdentifier):
        Destination.create(
            name=PlaceName("Ella Rock"),
            gn_identifier="   ",
            coordinates=Coordinates(6.85, 81.05),
            category_ids=(),
            description={},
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
            description={"overview": "Hiking trail"},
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


async def test_facility_category_snapshot_pairs_every_destination_with_facility_categories() -> None:
    """Read-only snapshot: each destination x each facility-type category, destination categories excluded."""
    repo = FakeSourceRegistryRepository()
    sigiriya = Destination.create(
        name=PlaceName("Sigiriya"),
        gn_identifier="GN-001",
        coordinates=Coordinates(7.957, 80.7603),
        category_ids=(),
        description={},
        at=NOW,
    )
    kandy = Destination.create(
        name=PlaceName("Kandy"),
        gn_identifier="GN-002",
        coordinates=Coordinates(7.2906, 80.6337),
        category_ids=(),
        description={},
        at=NOW,
    )
    sigiriya.approve(at=NOW)
    kandy.approve(at=NOW)
    await repo.add_destination(sigiriya)
    await repo.add_destination(kandy)
    repo.category_codes = {
        "ACCOMMODATION_FACILITIES": (uuid4(), CategoryType.FACILITY),
        "FOOD_BEVERAGE_FACILITIES": (uuid4(), CategoryType.FACILITY),
        "HISTORICAL_MONUMENT": (uuid4(), CategoryType.DESTINATION),
    }
    use_cases = SourceRegistryUseCases(repo, FakeEventPublisher(), clock=lambda: NOW)

    snapshot = await use_cases.list_facility_category_snapshot()

    assert {(s.destination_name, s.facility_category_name) for s in snapshot} == {
        ("Kandy", "Accommodation_facilities"),
        ("Kandy", "Food_beverage_facilities"),
        ("Sigiriya", "Accommodation_facilities"),
        ("Sigiriya", "Food_beverage_facilities"),
    }
    assert len(snapshot) == 4
    sigiriya_hotels = [
        s
        for s in snapshot
        if s.destination_name == "Sigiriya" and s.facility_category_name == "Accommodation_facilities"
    ]
    assert sigiriya_hotels[0].latitude == 7.957
    assert sigiriya_hotels[0].longitude == 80.7603
    assert sigiriya_hotels[0].category_code == "ACCOMMODATION_FACILITIES"


async def test_facility_category_snapshot_excludes_rejected_and_archived_destinations() -> None:
    """Only destinations that are still valid take part in scheduled scraping."""
    repo = FakeSourceRegistryRepository()
    pending = Destination.create(
        name=PlaceName("Pending Place"),
        gn_identifier="GN-101",
        coordinates=Coordinates(7.1, 80.1),
        category_ids=(),
        description={},
        at=NOW,
    )
    approved = Destination.create(
        name=PlaceName("Approved Place"),
        gn_identifier="GN-102",
        coordinates=Coordinates(7.2, 80.2),
        category_ids=(),
        description={},
        at=NOW,
    )
    approved.approve(at=NOW)
    rejected = Destination.create(
        name=PlaceName("Rejected Place"),
        gn_identifier="GN-103",
        coordinates=Coordinates(7.3, 80.3),
        category_ids=(),
        description={},
        at=NOW,
    )
    rejected.reject(at=NOW)
    archived = Destination.create(
        name=PlaceName("Archived Place"),
        gn_identifier="GN-104",
        coordinates=Coordinates(7.4, 80.4),
        category_ids=(),
        description={},
        at=NOW,
    )
    archived.approve(at=NOW)
    archived.archive(at=NOW)
    for destination in (pending, approved, rejected, archived):
        await repo.add_destination(destination)
    repo.category_codes = {
        "ACCOMMODATION_FACILITIES": (uuid4(), CategoryType.FACILITY),
    }
    use_cases = SourceRegistryUseCases(repo, FakeEventPublisher(), clock=lambda: NOW)

    snapshot = await use_cases.list_facility_category_snapshot()

    assert {record.destination_name for record in snapshot} == {
        "Approved Place",
    }


async def test_duplicate_link_flush_does_not_poison_session(db_session: AsyncSession) -> None:
    """A duplicate link translated to InvalidFacilityLink must not poison the outer transaction."""
    repository = SqlAlchemySourceRegistryRepository(db_session)
    destination = Destination.create(
        name=PlaceName("Duplicate Link Destination"),
        gn_identifier="GN-DUP-LINK",
        coordinates=Coordinates(7.0, 80.0),
        category_ids=(),
        description={},
        at=NOW,
    )
    facility = Facility.create(
        name=PlaceName("Duplicate Link Facility"),
        coordinates=Coordinates(7.001, 80.001),
        category_ids=(),
        details={},
        at=NOW,
    )
    await repository.add_destination(destination)
    await repository.add_facility(facility)
    link = DestinationFacility.create(
        destination_id=destination.id,
        facility_id=facility.id,
        distance_meters=100.0,
    )
    await repository.add_destination_facility(link)

    with pytest.raises(InvalidFacilityLink):
        await repository.add_destination_facility(link)

    # The same session must still be usable for subsequent writes in this transaction.
    second_facility = Facility.create(
        name=PlaceName("After Duplicate Facility"),
        coordinates=Coordinates(7.002, 80.002),
        category_ids=(),
        details={},
        at=NOW,
    )
    await repository.add_facility(second_facility)
    assert await repository.get_facility(second_facility.id)


async def test_ensure_facility_merges_categories_into_existing_facility() -> None:
    repo = FakeSourceRegistryRepository()
    events = FakeEventPublisher()
    use_cases = SourceRegistryUseCases(repository=repo, events=events, clock=lambda: NOW)

    primary, extra = uuid4(), uuid4()
    repo.categories[primary] = CategoryType.FACILITY
    repo.categories[extra] = CategoryType.FACILITY

    created = await use_cases.ensure_facility(
        RegisterFacilityCommand(
            name="Lake View Hotel",
            latitude=7.292,
            longitude=80.635,
            category_ids=(primary,),
        )
    )
    merged = await use_cases.ensure_facility(
        RegisterFacilityCommand(
            name="  lake view hotel ",
            latitude=7.292,
            longitude=80.635,
            category_ids=(primary, extra),
        )
    )

    assert merged.id == created.id
    assert merged.category_ids == (primary, extra)
    assert (await repo.get_facility(created.id)).category_ids == (primary, extra)


async def test_ensure_facility_link_is_idempotent_and_checks_link_existence() -> None:
    repo = FakeSourceRegistryRepository()
    use_cases = SourceRegistryUseCases(repository=repo, events=FakeEventPublisher(), clock=lambda: NOW)
    dest_cat, fac_cat = uuid4(), uuid4()
    repo.categories[dest_cat] = CategoryType.DESTINATION
    repo.categories[fac_cat] = CategoryType.FACILITY
    destination = await use_cases.register_destination(
        RegisterDestinationCommand(
            name="Ella Rock",
            gn_identifier="GN-123",
            latitude=6.85,
            longitude=81.05,
            category_ids=(dest_cat,),
        )
    )
    facility = await use_cases.register_facility(
        RegisterFacilityCommand(
            name="Trail Parking",
            latitude=6.851,
            longitude=81.051,
            category_ids=(fac_cat,),
        )
    )
    command = LinkFacilityCommand(destination_id=destination.id, facility_id=facility.id, distance_meters=150.0)

    await use_cases.ensure_facility_link(command)
    await use_cases.ensure_facility_link(command)

    assert await repo.link_exists(destination_id=destination.id, facility_id=facility.id) is True
    assert len(repo.links) == 1


async def test_ensure_facility_link_still_rejects_invalid_distance() -> None:
    repo = FakeSourceRegistryRepository()
    use_cases = SourceRegistryUseCases(repository=repo, events=FakeEventPublisher(), clock=lambda: NOW)
    dest_cat, fac_cat = uuid4(), uuid4()
    repo.categories[dest_cat] = CategoryType.DESTINATION
    repo.categories[fac_cat] = CategoryType.FACILITY
    destination = await use_cases.register_destination(
        RegisterDestinationCommand(
            name="Ella Rock",
            gn_identifier="GN-123",
            latitude=6.85,
            longitude=81.05,
            category_ids=(dest_cat,),
        )
    )
    facility = await use_cases.register_facility(
        RegisterFacilityCommand(
            name="Trail Parking",
            latitude=6.851,
            longitude=81.051,
            category_ids=(fac_cat,),
        )
    )

    with pytest.raises(InvalidFacilityLink):
        await use_cases.ensure_facility_link(
            LinkFacilityCommand(
                destination_id=destination.id,
                facility_id=facility.id,
                distance_meters=-1.0,
            )
        )

    assert len(repo.links) == 0


async def test_repository_update_facility_adds_missing_category_links(db_session: AsyncSession) -> None:
    repository = SqlAlchemySourceRegistryRepository(db_session)
    primary, extra = uuid4(), uuid4()
    db_session.add_all(
        [
            CategoryModel(
                id=primary,
                code=f"FAC_{primary.hex[:12]}",
                name="Primary facility",
                type=CategoryType.FACILITY.value,
                is_active=True,
            ),
            CategoryModel(
                id=extra,
                code=f"FAC_{extra.hex[:12]}",
                name="Extra facility",
                type=CategoryType.FACILITY.value,
                is_active=True,
            ),
        ]
    )
    await db_session.flush()

    facility = Facility.create(
        name=PlaceName("Category Merge Facility"),
        coordinates=Coordinates(7.01, 80.01),
        category_ids=(primary,),
        details={},
        at=NOW,
    )
    await repository.add_facility(facility)

    facility.merge_categories((extra,), at=NOW)
    await repository.update_facility(facility)

    stored = await repository.get_facility(facility.id)
    assert stored.category_ids == (primary, extra)


async def test_repository_link_exists_reports_existing_link(db_session: AsyncSession) -> None:
    repository = SqlAlchemySourceRegistryRepository(db_session)
    destination = Destination.create(
        name=PlaceName("Link Exists Destination"),
        gn_identifier="GN-LINK-EXISTS",
        coordinates=Coordinates(7.02, 80.02),
        category_ids=(),
        description={},
        at=NOW,
    )
    facility = Facility.create(
        name=PlaceName("Link Exists Facility"),
        coordinates=Coordinates(7.021, 80.021),
        category_ids=(),
        details={},
        at=NOW,
    )
    await repository.add_destination(destination)
    await repository.add_facility(facility)

    assert await repository.link_exists(destination_id=destination.id, facility_id=facility.id) is False

    await repository.add_destination_facility(
        DestinationFacility.create(
            destination_id=destination.id,
            facility_id=facility.id,
            distance_meters=75.0,
        )
    )

    assert await repository.link_exists(destination_id=destination.id, facility_id=facility.id) is True
