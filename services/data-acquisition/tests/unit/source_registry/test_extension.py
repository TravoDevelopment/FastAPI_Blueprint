"""Unit tests for source_registry extension: two-phase auto-approval, payload lifecycle, pgvector & Neo4j."""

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
from app.modules.source_registry.domain.events import DestinationApproved, FacilityApproved
from app.modules.source_registry.domain.policies import (
    build_destination_embedding_specs,
    build_facility_embedding_specs,
)
from app.modules.source_registry.domain.value_objects import CategoryType, EmbeddingType, RecordStatus
from tests.unit.source_registry.fakes import (
    FakeEmbeddingService,
    FakeEventPublisher,
    FakeGraphRepository,
    FakeOutboxRepository,
    FakeSourceRegistryRepository,
    FakeTripleExtractor,
)


def _build_use_cases() -> tuple[
    SourceRegistryUseCases,
    FakeSourceRegistryRepository,
    FakeEventPublisher,
    FakeGraphRepository,
    FakeOutboxRepository,
]:
    repo = FakeSourceRegistryRepository()
    events = FakeEventPublisher()
    graph = FakeGraphRepository()
    outbox = FakeOutboxRepository()
    fixed_now = datetime(2026, 12, 31, 12, 0, tzinfo=UTC)
    use_cases = SourceRegistryUseCases(
        repo,
        events,
        clock=lambda: fixed_now,
        embedding_service=FakeEmbeddingService(),
        triple_extractor=FakeTripleExtractor(),
        graph_repository=graph,
        outbox_repository=outbox,
    )
    return use_cases, repo, events, graph, outbox


@pytest.mark.asyncio
async def test_two_phase_auto_approval_approves_destinations_then_facilities() -> None:
    use_cases, _repo, events, _graph, _outbox = _build_use_cases()
    dest_cat = await use_cases.create_category(
        CreateCategoryCommand(code="HERITAGE", name="Heritage", type=CategoryType.DESTINATION)
    )
    fac_cat = await use_cases.create_category(
        CreateCategoryCommand(code="PARKING", name="Parking", type=CategoryType.FACILITY)
    )

    dest = await use_cases.register_destination(
        RegisterDestinationCommand(
            name="Lipton's Seat",
            gn_identifier="GN-001",
            latitude=6.78,
            longitude=81.01,
            category_ids=(dest_cat.id,),
            description={"overview": "Scenic viewpoint"},
            payload={"raw": "discovered"},
        )
    )
    assert dest.status is RecordStatus.PENDING
    assert dest.payload == {"raw": "discovered"}

    fac = await use_cases.register_facility(
        RegisterFacilityCommand(
            name="Parking Area",
            latitude=6.781,
            longitude=81.011,
            category_ids=(fac_cat.id,),
            details={"summary": "Paved lot", "capacity": "40"},
            payload={"raw_fac": "discovered"},
        )
    )
    await use_cases.link_facility(
        LinkFacilityCommand(destination_id=dest.id, facility_id=fac.id, distance_meters=120.0)
    )

    # Without a source reference on destination, Phase 1 skips destination and Phase 2 skips facility.
    skipped_result = await use_cases.run_automated_approval_pipeline(limit=10)
    assert skipped_result.destinations_approved == 0
    assert skipped_result.facilities_approved == 0
    assert skipped_result.skipped == 1

    # Add source reference -> Phase 1 approves destination, then Phase 2 approves facility.
    await use_cases.add_source_reference(
        AddSourceReferenceCommand(url="https://example.com/liptons-seat", destination_id=dest.id)
    )
    result = await use_cases.run_automated_approval_pipeline(limit=10)
    assert result.destinations_approved == 1
    assert result.facilities_approved == 1

    approved_dest = await use_cases.get_destination(dest.id)
    approved_fac = await use_cases.get_facility(fac.id)
    assert approved_dest.status is RecordStatus.APPROVED
    assert approved_dest.payload["status"] == "approved"
    assert approved_dest.payload["raw"] == "discovered"
    assert approved_fac.status is RecordStatus.APPROVED
    assert approved_fac.payload["status"] == "approved"
    assert any(isinstance(e, DestinationApproved) for e in events.scheduled)
    assert any(isinstance(e, FacilityApproved) for e in events.scheduled)


@pytest.mark.asyncio
async def test_indexing_approved_records_persists_typed_embeddings_and_triples() -> None:
    use_cases, repo, _events, graph, outbox = _build_use_cases()
    dest_cat = await use_cases.create_category(
        CreateCategoryCommand(code="NATURE", name="Nature", type=CategoryType.DESTINATION)
    )
    fac_cat = await use_cases.create_category(
        CreateCategoryCommand(code="RESTROOM", name="Restroom", type=CategoryType.FACILITY)
    )

    dest = await use_cases.register_destination(
        RegisterDestinationCommand(
            name="Horton Plains",
            gn_identifier="GN-002",
            latitude=6.80,
            longitude=80.80,
            category_ids=(dest_cat.id,),
            description={"overview": "Montane grassland plateau"},
        )
    )
    await use_cases.add_source_reference(
        AddSourceReferenceCommand(url="https://example.com/horton", destination_id=dest.id)
    )
    fac = await use_cases.register_facility(
        RegisterFacilityCommand(
            name="Visitor Center Restroom",
            latitude=6.801,
            longitude=80.801,
            category_ids=(fac_cat.id,),
            details={"summary": "Public restroom", "accessible": "yes"},
        )
    )
    await use_cases.link_facility(LinkFacilityCommand(destination_id=dest.id, facility_id=fac.id, distance_meters=50.0))
    await use_cases.run_automated_approval_pipeline(limit=10)

    await use_cases.index_approved_destination(dest.id)
    await use_cases.index_approved_facility(fac.id)

    assert ("destination", dest.id, "name", EmbeddingType.DESTINATION_NAME.value) in repo.embeddings
    assert ("destination", dest.id, "description", EmbeddingType.DESTINATION_DESCRIPTION.value) in repo.embeddings
    assert ("destination", dest.id, "categories", EmbeddingType.DESTINATION_CATEGORY.value) in repo.embeddings
    assert ("facility", fac.id, "name", EmbeddingType.FACILITY_NAME.value) in repo.embeddings
    assert ("facility", fac.id, "description", EmbeddingType.FACILITY_DESCRIPTION.value) in repo.embeddings
    assert ("facility", fac.id, "details.accessible", EmbeddingType.FACILITY_ATTRIBUTE.value) in repo.embeddings

    assert any(t.predicate == "IN_CATEGORY" and t.subject_id == str(dest.id) for t in graph.triples)
    assert any(
        t.predicate == "HAS_FACILITY" and t.subject_id == str(dest.id) and t.object_id_or_value == str(fac.id)
        for t in graph.triples
    )

    await use_cases.request_reindex_destination(dest.id)
    await use_cases.request_reindex_facility(fac.id)
    assert [e.event_type for e in outbox.events] == ["DestinationApproved", "FacilityApproved"]


def test_embedding_spec_classification_for_destination_and_facility() -> None:
    use_cases, repo, _events, _graph, _outbox = _build_use_cases()
    assert use_cases is not None
    assert repo is not None
    from app.modules.source_registry.domain.entities import Destination, Facility
    from app.modules.source_registry.domain.value_objects import Coordinates, PlaceName

    now = datetime(2026, 12, 31, 12, 0, tzinfo=UTC)
    dest = Destination.create(
        name=PlaceName("Sigiriya"),
        gn_identifier="GN-100",
        coordinates=Coordinates(7.95, 80.76),
        category_ids=(uuid4(),),
        description={"overview": "Ancient rock fortress"},
        at=now,
    )
    dest_specs = build_destination_embedding_specs(dest, category_names=["Heritage"])
    assert {s.embedding_type for s in dest_specs} == {
        EmbeddingType.DESTINATION_NAME,
        EmbeddingType.DESTINATION_DESCRIPTION,
        EmbeddingType.DESTINATION_CATEGORY,
    }

    fac = Facility.create(
        name=PlaceName("Ticket Counter"),
        coordinates=Coordinates(7.951, 80.761),
        category_ids=(uuid4(),),
        details={"summary": "Main entrance tickets", "hours": "07:00-17:30"},
        at=now,
    )
    fac_specs = build_facility_embedding_specs(fac, category_names=["Ticketing"])
    assert {s.embedding_type for s in fac_specs} == {
        EmbeddingType.FACILITY_NAME,
        EmbeddingType.FACILITY_DESCRIPTION,
        EmbeddingType.FACILITY_ATTRIBUTE,
    }
