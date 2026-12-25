"""PostgreSQL concurrency integration tests for source_registry duplicate prevention and savepoints."""

import asyncio
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
import sqlalchemy as sa
from sqlalchemy.ext.asyncio import AsyncSession

from app.main import db
from app.modules.source_registry.application.use_cases import (
    AddSourceReferenceCommand,
    LinkFacilityCommand,
    RegisterDestinationCommand,
    RegisterFacilityCommand,
    SourceRegistryUseCases,
)
from app.modules.source_registry.domain.entities import Destination
from app.modules.source_registry.domain.exceptions import DuplicateRegistryRecord
from app.modules.source_registry.domain.value_objects import Coordinates, PlaceName
from app.modules.source_registry.infrastructure.persistence.models import (
    DestinationFacilityModel,
    DestinationModel,
    FacilityModel,
    SourceReferenceModel,
)
from app.modules.source_registry.infrastructure.persistence.sqlalchemy_source_registry_repository import (
    SqlAlchemySourceRegistryRepository,
)

NOW = datetime(2026, 12, 9, 12, 0, tzinfo=UTC)


class _NoopEvents:
    def publish_after_commit(self, _events: object) -> None:
        return None


def _use_cases(session: AsyncSession) -> SourceRegistryUseCases:
    return SourceRegistryUseCases(
        repository=SqlAlchemySourceRegistryRepository(session),
        events=_NoopEvents(),  # type: ignore[arg-type]
        clock=lambda: NOW,
    )


async def test_concurrent_ensure_facility_link_and_source_reference_are_idempotent() -> None:
    """Simultaneous inserts across two independent PostgreSQL sessions produce one row each."""
    suffix = uuid4().hex[:8]
    dest_name = f"Concurrency Dest {suffix}"
    fac_name = f"Concurrency Fac {suffix}"
    ref_url = f"https://example.com/places/{suffix}"
    created_dest_id: UUID | None = None
    created_fac_id: UUID | None = None

    try:
        async with AsyncSession(db._engine) as setup_session:
            dest = await _use_cases(setup_session).ensure_destination(
                RegisterDestinationCommand(
                    name=dest_name,
                    gn_identifier=f"GN-{suffix}",
                    latitude=7.29,
                    longitude=80.63,
                    category_ids=(),
                )
            )
            created_dest_id = dest.id
            await setup_session.commit()

        async def _run_ensure_facility() -> UUID:
            async with AsyncSession(db._engine) as session:
                fac = await _use_cases(session).ensure_facility(
                    RegisterFacilityCommand(
                        name=fac_name,
                        latitude=7.291,
                        longitude=80.631,
                        category_ids=(),
                    )
                )
                await session.commit()
                return fac.id

        fac_id_a, fac_id_b = await asyncio.gather(_run_ensure_facility(), _run_ensure_facility())
        assert fac_id_a == fac_id_b
        created_fac_id = fac_id_a
        dest_id = created_dest_id
        fac_id = created_fac_id

        async def _run_ensure_link() -> None:
            async with AsyncSession(db._engine) as session:
                await _use_cases(session).ensure_facility_link(
                    LinkFacilityCommand(
                        destination_id=dest_id,
                        facility_id=fac_id,
                        distance_meters=120.0,
                    )
                )
                await session.commit()

        await asyncio.gather(_run_ensure_link(), _run_ensure_link())

        async def _run_ensure_ref() -> UUID | None:
            async with AsyncSession(db._engine) as session:
                ref = await _use_cases(session).ensure_source_reference(
                    AddSourceReferenceCommand(
                        url=ref_url,
                        facility_id=created_fac_id,
                    )
                )
                await session.commit()
                return None if ref is None else ref.id

        ref_results = await asyncio.gather(_run_ensure_ref(), _run_ensure_ref())
        assert sum(1 for r in ref_results if r is not None) == 1

        async with AsyncSession(db._engine) as verify_session:
            fac_count = await verify_session.scalar(
                sa.select(sa.func.count()).select_from(FacilityModel).where(FacilityModel.name == fac_name)
            )
            link_count = await verify_session.scalar(
                sa.select(sa.func.count())
                .select_from(DestinationFacilityModel)
                .where(
                    DestinationFacilityModel.destination_id == created_dest_id,
                    DestinationFacilityModel.facility_id == created_fac_id,
                )
            )
            ref_count = await verify_session.scalar(
                sa.select(sa.func.count())
                .select_from(SourceReferenceModel)
                .where(
                    SourceReferenceModel.facility_id == created_fac_id,
                    SourceReferenceModel.url == ref_url,
                )
            )
            assert fac_count == 1
            assert link_count == 1
            assert ref_count == 1
    finally:
        async with AsyncSession(db._engine) as cleanup_session:
            if created_fac_id is not None:
                await cleanup_session.execute(
                    sa.delete(SourceReferenceModel).where(SourceReferenceModel.facility_id == created_fac_id)
                )
                await cleanup_session.execute(
                    sa.delete(DestinationFacilityModel).where(DestinationFacilityModel.facility_id == created_fac_id)
                )
                await cleanup_session.execute(sa.delete(FacilityModel).where(FacilityModel.id == created_fac_id))
            if created_dest_id is not None:
                await cleanup_session.execute(sa.delete(DestinationModel).where(DestinationModel.id == created_dest_id))
            await cleanup_session.commit()


async def test_nested_savepoint_keeps_transaction_valid_after_duplicate_destination() -> None:
    """Catching DuplicateRegistryRecord leaves the outer PostgreSQL transaction usable."""
    suffix = uuid4().hex[:8]
    dest_name = f"Savepoint Dest {suffix}"
    gn = f"GN-SP-{suffix}"

    async with AsyncSession(db._engine) as session:
        repo = SqlAlchemySourceRegistryRepository(session)
        uc = _use_cases(session)
        created = await uc.register_destination(
            RegisterDestinationCommand(name=dest_name, gn_identifier=gn, latitude=7.0, longitude=80.0, category_ids=())
        )
        duplicate = Destination.create(
            name=PlaceName(dest_name),
            gn_identifier=gn,
            coordinates=Coordinates(7.0, 80.0),
            category_ids=(),
            description={},
            at=NOW,
            taken=False,
        )
        with pytest.raises(DuplicateRegistryRecord):
            await repo.add_destination(duplicate)
        found = await repo.find_destination(name=PlaceName(dest_name), gn_identifier=gn)
        assert found is not None
        assert found.id == created.id
        await session.rollback()
