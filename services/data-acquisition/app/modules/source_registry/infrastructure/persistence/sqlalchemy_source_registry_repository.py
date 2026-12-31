"""
ADAPTER: the `SourceRegistryRepository` port implemented with SQLAlchemy.

Its only job is translation: entity -> table row when saving, table row -> entity when loading. No
business rules here, and no commit: the request commits when the response is successful.

SourceInUse is raised when a scraping job FK RESTRICT prevents deletion (IntegrityError from DB).
"""

import builtins
from collections.abc import Sequence
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import delete, func, insert, literal, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.source_registry.application.ports import (
    CategoryRecord,
    DestinationIndexingContext,
    DestinationPage,
    FacilityCategorySnapshotRecord,
    FacilityIndexingContext,
    FacilityPage,
    GeneratedEmbedding,
    LinkedFacilityRecord,
    SourcePage,
    SourceRegistryRepository,
)
from app.modules.source_registry.domain.entities import (
    AcquisitionSource,
    Category,
    Destination,
    DestinationFacility,
    Facility,
    SourceReference,
)
from app.modules.source_registry.domain.exceptions import (
    CategoryNotFound,
    DuplicateRegistryRecord,
    InvalidFacilityLink,
    RegistryRecordNotFound,
    SourceInUse,
    SourceNameTaken,
    SourceNotFound,
)
from app.modules.source_registry.domain.value_objects import (
    CategoryType,
    Coordinates,
    PlaceName,
    RecordStatus,
    ReferenceUrl,
    SourceDescription,
    SourceName,
    SourceUrlList,
    VerificationStatus,
)
from app.modules.source_registry.infrastructure.persistence.models import (
    AcquisitionSourceModel,
    CategoryModel,
    DestinationFacilityModel,
    DestinationModel,
    FacilityModel,
    RegistryEmbeddingModel,
    SourceReferenceModel,
    destination_categories,
    facility_categories,
)


class SqlAlchemySourceRegistryRepository(SourceRegistryRepository):
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, source: AcquisitionSource) -> None:
        row = AcquisitionSourceModel(
            id=source.id,
            name=source.name.value,
            name_key=source.name.key,
            description=source.description.value,
            is_enabled=source.is_enabled,
            source_urls=[u.value for u in source.source_urls.urls],
            created_by=source.created_by,
            updated_by=source.updated_by,
            version=1,
        )
        self.session.add(row)
        await self._flush_name(source.name)
        source.created_at, source.updated_at = row.created_at, row.updated_at

    async def get(self, source_id: UUID) -> AcquisitionSource:
        row = await self.session.get(AcquisitionSourceModel, source_id, populate_existing=True)
        if row is None:
            raise SourceNotFound()
        return self._to_entity(row)

    async def list(
        self,
        *,
        is_enabled: bool | None,
        name_contains: str | None,
        offset: int,
        limit: int,
    ) -> SourcePage:
        conditions = []
        if is_enabled is not None:
            conditions.append(AcquisitionSourceModel.is_enabled == is_enabled)
        if name_contains is not None:
            conditions.append(AcquisitionSourceModel.name_key.contains(name_contains.casefold(), autoescape=True))

        total = await self.session.scalar(select(func.count()).select_from(AcquisitionSourceModel).where(*conditions))
        rows = await self.session.scalars(
            select(AcquisitionSourceModel)
            .where(*conditions)
            .order_by(AcquisitionSourceModel.name_key, AcquisitionSourceModel.id)
            .offset(offset)
            .limit(limit)
        )
        return SourcePage(sources=[self._to_entity(r) for r in rows], total=total or 0)

    async def update(self, source: AcquisitionSource) -> None:
        row = await self.session.get(AcquisitionSourceModel, source.id)
        if row is None:
            raise SourceNotFound()
        row.name = source.name.value
        row.name_key = source.name.key
        row.description = source.description.value
        row.is_enabled = source.is_enabled
        row.source_urls = [u.value for u in source.source_urls.urls]
        row.updated_by = source.updated_by
        row.version += 1
        await self._flush_name(source.name)
        await self.session.refresh(row, ["updated_at"])
        source.updated_at = row.updated_at

    async def delete(self, source_id: UUID) -> None:
        try:
            result = await self.session.execute(
                delete(AcquisitionSourceModel).where(AcquisitionSourceModel.id == source_id)
            )
        except IntegrityError as e:
            raise SourceInUse("Cannot delete source: one or more scraping jobs still reference it") from e
        if result.rowcount == 0:  # type: ignore[attr-defined]
            raise SourceNotFound()

    async def name_exists(self, name: SourceName, *, except_id: UUID | None = None) -> bool:
        query = select(AcquisitionSourceModel.id).where(AcquisitionSourceModel.name_key == name.key)
        if except_id is not None:
            query = query.where(AcquisitionSourceModel.id != except_id)
        return await self.session.scalar(query.limit(1)) is not None

    async def _flush_name(self, name: SourceName) -> None:
        """Sends the SQL now. If two requests save the same name_key at once, the unique index wins -> 409."""
        try:
            await self.session.flush()
        except IntegrityError as e:
            raise SourceNameTaken(f"A source named {name.value!r} already exists") from e

    @staticmethod
    def _to_entity(row: AcquisitionSourceModel) -> AcquisitionSource:
        """Table row -> entity (value objects are rebuilt, so loaded data is checked too)."""
        return AcquisitionSource(
            id=row.id,
            name=SourceName(row.name),
            description=SourceDescription(row.description),
            is_enabled=row.is_enabled,
            source_urls=SourceUrlList(row.source_urls),
            created_by=row.created_by,
            updated_by=row.updated_by,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    async def add_destination(self, destination: Destination) -> None:
        row = DestinationModel(
            id=destination.id,
            name=destination.name.value,
            name_key=destination.name.value.casefold(),
            gn_identifier=destination.gn_identifier,
            latitude=destination.coordinates.latitude,
            longitude=destination.coordinates.longitude,
            description=destination.description,
            youtube_urls=list(destination.youtube_urls),
            image_urls=list(destination.image_urls),
            status=destination.status.value,
            payload=dict(destination.payload),
            version=1,
        )
        try:
            async with self.session.begin_nested():
                self.session.add(row)
                await self.session.flush()
        except IntegrityError as exc:
            raise DuplicateRegistryRecord(f"Destination {destination.name.value!r} already exists") from exc
        if destination.category_ids:
            await self.session.execute(
                insert(destination_categories),
                [{"destination_id": destination.id, "category_id": cid} for cid in destination.category_ids],
            )
            await self.session.flush()
        destination.created_at, destination.updated_at = row.created_at, row.updated_at

    async def get_destination(self, destination_id: UUID) -> Destination:
        row = await self.session.get(DestinationModel, destination_id, populate_existing=True)
        if row is None:
            raise RegistryRecordNotFound()
        return await self._to_destination(row)

    async def update_destination(self, destination: Destination) -> None:
        row = await self.session.get(DestinationModel, destination.id)
        if row is None:
            raise RegistryRecordNotFound()
        row.name = destination.name.value
        row.name_key = destination.name.value.casefold()
        row.gn_identifier = destination.gn_identifier
        row.latitude = destination.coordinates.latitude
        row.longitude = destination.coordinates.longitude
        row.description = destination.description
        row.youtube_urls = list(destination.youtube_urls)
        row.image_urls = list(destination.image_urls)
        row.status = destination.status.value
        row.payload = dict(destination.payload)
        row.version += 1
        try:
            async with self.session.begin_nested():
                await self.session.flush()
        except IntegrityError as exc:
            raise DuplicateRegistryRecord(f"Destination {destination.name.value!r} already exists") from exc
        await self.session.refresh(row, ["updated_at"])
        destination.updated_at = row.updated_at

    async def add_facility(self, facility: Facility) -> None:
        row = FacilityModel(
            id=facility.id,
            name=facility.name.value,
            name_key=facility.name.value.casefold(),
            latitude=facility.coordinates.latitude,
            longitude=facility.coordinates.longitude,
            details=facility.details,
            status=facility.status.value,
            payload=dict(facility.payload),
            version=1,
        )
        try:
            async with self.session.begin_nested():
                self.session.add(row)
                await self.session.flush()
        except IntegrityError as exc:
            raise DuplicateRegistryRecord(f"Facility {facility.name.value!r} already exists") from exc
        if facility.category_ids:
            await self.session.execute(
                insert(facility_categories),
                [{"facility_id": facility.id, "category_id": cid} for cid in facility.category_ids],
            )
            await self.session.flush()
        facility.created_at, facility.updated_at = row.created_at, row.updated_at

    async def get_facility(self, facility_id: UUID) -> Facility:
        row = await self.session.get(FacilityModel, facility_id, populate_existing=True)
        if row is None:
            raise RegistryRecordNotFound()
        return await self._to_facility(row)

    async def update_facility(self, facility: Facility) -> None:
        row = await self.session.get(FacilityModel, facility.id)
        if row is None:
            raise RegistryRecordNotFound()
        row.name = facility.name.value
        row.name_key = facility.name.value.casefold()
        row.latitude = facility.coordinates.latitude
        row.longitude = facility.coordinates.longitude
        row.details = dict(facility.details)
        row.status = facility.status.value
        row.payload = dict(facility.payload)
        row.version += 1
        try:
            async with self.session.begin_nested():
                await self.session.flush()
        except IntegrityError as exc:
            raise DuplicateRegistryRecord(f"Facility {facility.name.value!r} already exists") from exc
        await self._add_missing_facility_categories(facility)
        await self.session.refresh(row, ["updated_at"])
        facility.updated_at = row.updated_at

    async def _add_missing_facility_categories(self, facility: Facility) -> None:
        """Adds category links the stored facility does not have yet; tolerates a concurrent writer."""
        if not facility.category_ids:
            return
        existing = set(
            await self.session.scalars(
                select(facility_categories.c.category_id).where(
                    facility_categories.c.facility_id == facility.id,
                )
            )
        )
        missing = [category_id for category_id in facility.category_ids if category_id not in existing]
        if not missing:
            return
        try:
            async with self.session.begin_nested():
                await self.session.execute(
                    insert(facility_categories),
                    [{"facility_id": facility.id, "category_id": category_id} for category_id in missing],
                )
        except IntegrityError:
            stored = set(
                await self.session.scalars(
                    select(facility_categories.c.category_id).where(
                        facility_categories.c.facility_id == facility.id,
                        facility_categories.c.category_id.in_(missing),
                    )
                )
            )
            if not set(missing).issubset(stored):
                raise

    async def get_category_types(self, category_ids: tuple[UUID, ...]) -> dict[UUID, CategoryType]:
        if not category_ids:
            return {}
        rows = await self.session.scalars(
            select(CategoryModel).where(
                CategoryModel.id.in_(category_ids),
                CategoryModel.is_active.is_(True),
            )
        )
        return {row.id: CategoryType(row.type) for row in rows}

    async def add_destination_facility(self, link: DestinationFacility) -> None:
        # ON CONFLICT keeps a concurrent duplicate from poisoning the session; the
        # composite primary key remains the final guard at the database level.
        statement = (
            pg_insert(DestinationFacilityModel)
            .values(
                destination_id=link.destination_id,
                facility_id=link.facility_id,
                distance_meters=link.distance_meters,
                distance_type=link.distance_type,
            )
            .on_conflict_do_nothing(index_elements=["destination_id", "facility_id"])
        )
        result = await self.session.execute(statement)
        if result.rowcount == 0:  # type: ignore[attr-defined]
            raise InvalidFacilityLink("Facility is already linked to this destination")

    async def link_exists(self, *, destination_id: UUID, facility_id: UUID) -> bool:
        query = select(DestinationFacilityModel.destination_id).where(
            DestinationFacilityModel.destination_id == destination_id,
            DestinationFacilityModel.facility_id == facility_id,
        )
        return await self.session.scalar(query.limit(1)) is not None

    async def add_source_reference(self, source: SourceReference) -> None:
        row = SourceReferenceModel(
            id=source.id,
            url=source.url.value,
            destination_id=source.destination_id,
            facility_id=source.facility_id,
            collected_at=source.collected_at,
            verification_status=source.verification_status.value,
            version=1,
        )
        try:
            async with self.session.begin_nested():
                self.session.add(row)
                await self.session.flush()
        except IntegrityError as exc:
            raise DuplicateRegistryRecord("Source reference already exists for this record") from exc
        source.created_at, source.updated_at = row.created_at, row.updated_at

    async def find_destination(self, *, name: PlaceName, gn_identifier: str) -> Destination | None:
        row = await self.session.scalar(
            select(DestinationModel).where(
                DestinationModel.name_key == name.value.casefold(),
                DestinationModel.gn_identifier == gn_identifier.strip(),
            )
        )
        return None if row is None else await self._to_destination(row)

    async def find_facility(self, *, name: PlaceName, coordinates: Coordinates) -> Facility | None:
        row = await self.session.scalar(
            select(FacilityModel).where(
                FacilityModel.name_key == name.value.casefold(),
                FacilityModel.latitude == coordinates.latitude,
                FacilityModel.longitude == coordinates.longitude,
            )
        )
        return None if row is None else await self._to_facility(row)

    async def get_category_ids_by_codes(self, codes: tuple[str, ...], *, expected: CategoryType) -> dict[str, UUID]:
        normalized = tuple(code.strip().upper() for code in codes if code.strip())
        if not normalized:
            return {}
        rows = await self.session.scalars(
            select(CategoryModel).where(
                CategoryModel.code.in_(normalized),
                CategoryModel.type == expected.value,
                CategoryModel.is_active.is_(True),
            )
        )
        return {row.code: row.id for row in rows}

    async def source_reference_exists(
        self,
        *,
        url: ReferenceUrl,
        destination_id: UUID | None,
        facility_id: UUID | None,
    ) -> bool:
        query = select(SourceReferenceModel.id).where(SourceReferenceModel.url == url.value)
        if destination_id is not None:
            query = query.where(SourceReferenceModel.destination_id == destination_id)
        else:
            query = query.where(SourceReferenceModel.facility_id == facility_id)
        return await self.session.scalar(query.limit(1)) is not None

    async def _to_destination(self, row: DestinationModel) -> Destination:
        category_rows = await self.session.scalars(
            select(destination_categories.c.category_id).where(destination_categories.c.destination_id == row.id)
        )
        return Destination(
            id=row.id,
            name=PlaceName(row.name),
            gn_identifier=row.gn_identifier,
            coordinates=Coordinates(row.latitude, row.longitude),
            category_ids=tuple(category_rows),
            description=row.description,
            youtube_urls=tuple(row.youtube_urls or ()),
            image_urls=tuple(row.image_urls or ()),
            status=RecordStatus(row.status),
            payload=dict(row.payload or {}),
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    async def _to_facility(self, row: FacilityModel) -> Facility:
        category_rows = await self.session.scalars(
            select(facility_categories.c.category_id).where(facility_categories.c.facility_id == row.id)
        )
        return Facility(
            id=row.id,
            name=PlaceName(row.name),
            coordinates=Coordinates(row.latitude, row.longitude),
            category_ids=tuple(category_rows),
            details=dict(row.details),
            status=RecordStatus(row.status),
            payload=dict(row.payload or {}),
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    async def list_destinations(
        self,
        *,
        status: RecordStatus | None,
        gn_identifier: str | None,
        name_contains: str | None,
        offset: int,
        limit: int,
    ) -> DestinationPage:
        conditions = []
        if status is not None:
            conditions.append(DestinationModel.status == status.value)
        if gn_identifier is not None:
            conditions.append(DestinationModel.gn_identifier == gn_identifier.strip())
        if name_contains is not None:
            conditions.append(DestinationModel.name_key.contains(name_contains.casefold(), autoescape=True))

        total = await self.session.scalar(select(func.count()).select_from(DestinationModel).where(*conditions))
        rows = await self.session.scalars(
            select(DestinationModel)
            .where(*conditions)
            .order_by(DestinationModel.name_key, DestinationModel.id)
            .offset(offset)
            .limit(limit)
        )
        destinations = [await self._to_destination(row) for row in rows]
        return DestinationPage(destinations=destinations, total=total or 0)

    async def list_facilities(
        self,
        *,
        status: RecordStatus | None,
        name_contains: str | None,
        offset: int,
        limit: int,
    ) -> FacilityPage:
        conditions = []
        if status is not None:
            conditions.append(FacilityModel.status == status.value)
        if name_contains is not None:
            conditions.append(FacilityModel.name_key.contains(name_contains.casefold(), autoescape=True))

        total = await self.session.scalar(select(func.count()).select_from(FacilityModel).where(*conditions))
        rows = await self.session.scalars(
            select(FacilityModel)
            .where(*conditions)
            .order_by(FacilityModel.name_key, FacilityModel.id)
            .offset(offset)
            .limit(limit)
        )
        facilities = [await self._to_facility(row) for row in rows]
        return FacilityPage(facilities=facilities, total=total or 0)

    async def add_category(self, category: Category) -> None:
        row = CategoryModel(
            id=category.id,
            code=category.code,
            name=category.name,
            type=category.type.value,
            is_active=category.is_active,
            parent_category_id=category.parent_category_id,
        )
        self.session.add(row)
        try:
            await self.session.flush()
        except IntegrityError as exc:
            raise DuplicateRegistryRecord(f"Category {category.code!r} already exists") from exc

    async def get_category(self, category_id: UUID) -> Category:
        row = await self.session.get(CategoryModel, category_id, populate_existing=True)
        if row is None:
            raise CategoryNotFound()
        return self._to_category(row)

    async def list_categories(
        self,
        *,
        category_type: CategoryType | None,
        active_only: bool,
        parent_category_id: UUID | None = None,
        roots_only: bool = False,
    ) -> builtins.list[CategoryRecord]:
        conditions = []
        if category_type is not None:
            conditions.append(CategoryModel.type == category_type.value)
        if active_only:
            conditions.append(CategoryModel.is_active.is_(True))
        if roots_only:
            conditions.append(CategoryModel.parent_category_id.is_(None))
        elif parent_category_id is not None:
            conditions.append(CategoryModel.parent_category_id == parent_category_id)
        rows = await self.session.scalars(
            select(CategoryModel).where(*conditions).order_by(CategoryModel.type, CategoryModel.code)
        )
        return [self._to_category(row) for row in rows]

    @staticmethod
    def _to_category(row: CategoryModel) -> Category:
        return Category(
            id=row.id,
            code=row.code,
            name=row.name,
            type=CategoryType(row.type),
            is_active=row.is_active,
            parent_category_id=row.parent_category_id,
        )

    async def list_destination_facilities(self, destination_id: UUID) -> builtins.list[LinkedFacilityRecord]:
        rows = (
            await self.session.execute(
                select(FacilityModel, DestinationFacilityModel.distance_meters, DestinationFacilityModel.distance_type)
                .join(DestinationFacilityModel, DestinationFacilityModel.facility_id == FacilityModel.id)
                .where(DestinationFacilityModel.destination_id == destination_id)
                .order_by(DestinationFacilityModel.distance_meters, FacilityModel.name_key)
            )
        ).all()
        return [
            LinkedFacilityRecord(
                facility=await self._to_facility(fac_row),
                distance_meters=distance_meters,
                distance_type=distance_type,
            )
            for fac_row, distance_meters, distance_type in rows
        ]

    async def list_source_references(
        self,
        *,
        destination_id: UUID | None,
        facility_id: UUID | None,
    ) -> builtins.list[SourceReference]:
        conditions = []
        if destination_id is not None:
            conditions.append(SourceReferenceModel.destination_id == destination_id)
        if facility_id is not None:
            conditions.append(SourceReferenceModel.facility_id == facility_id)
        rows = await self.session.scalars(
            select(SourceReferenceModel).where(*conditions).order_by(SourceReferenceModel.collected_at.desc())
        )
        return [
            SourceReference(
                id=row.id,
                url=ReferenceUrl(row.url),
                destination_id=row.destination_id,
                facility_id=row.facility_id,
                collected_at=row.collected_at,
                verification_status=VerificationStatus(row.verification_status),
                created_at=row.created_at,
                updated_at=row.updated_at,
            )
            for row in rows
        ]

    async def get_discovery_snapshot(
        self,
    ) -> builtins.list[tuple[UUID, str, UUID, str]]:
        """
        Distinct (destination x facility category) pairs reachable through the link tables:
        destination -> linked facilities -> each facility's facility-type categories.

        Returns tuples of (destination_id, destination_name, facility_category_id, facility_category_name),
        ordered by destination name then category name.
        """
        stmt = (
            select(
                DestinationModel.id,
                DestinationModel.name,
                CategoryModel.id,
                CategoryModel.name,
            )
            .select_from(DestinationModel)
            .join(DestinationFacilityModel, DestinationFacilityModel.destination_id == DestinationModel.id)
            .join(facility_categories, facility_categories.c.facility_id == DestinationFacilityModel.facility_id)
            .join(CategoryModel, CategoryModel.id == facility_categories.c.category_id)
            .where(
                CategoryModel.type == CategoryType.FACILITY.value,
                CategoryModel.is_active.is_(True),
            )
            .distinct()
            .order_by(DestinationModel.name, CategoryModel.name)
        )
        rows = (await self.session.execute(stmt)).all()
        return [
            (destination_id, destination_name, category_id, category_name)
            for destination_id, destination_name, category_id, category_name in rows
        ]

    async def list_facility_category_snapshot(
        self,
        *,
        gn_identifiers: Sequence[str] | None = None,
    ) -> builtins.list[FacilityCategorySnapshotRecord]:
        """
        Read-only snapshot: every destination crossed with every facility-type category.

        Pairs each destination with each category whose type is 'facility'; destination-type
        categories are ignored. Ordered by destination name then category name.
        """
        stmt = (
            select(
                DestinationModel.id,
                DestinationModel.name,
                DestinationModel.latitude,
                DestinationModel.longitude,
                CategoryModel.id,
                CategoryModel.name,
                CategoryModel.code,
            )
            .select_from(DestinationModel)
            .join(CategoryModel, literal(True))
            .where(
                CategoryModel.type == CategoryType.FACILITY.value,
                CategoryModel.is_active.is_(True),
                DestinationModel.status == RecordStatus.APPROVED.value,
            )
        )
        if gn_identifiers:
            stmt = stmt.where(DestinationModel.gn_identifier.in_(gn_identifiers))
        stmt = stmt.order_by(DestinationModel.name, CategoryModel.name)
        rows = (await self.session.execute(stmt)).all()
        return [
            FacilityCategorySnapshotRecord(
                destination_id=destination_id,
                destination_name=destination_name,
                latitude=latitude,
                longitude=longitude,
                facility_category_id=category_id,
                facility_category_name=category_name,
                category_code=category_code,
            )
            for (
                destination_id,
                destination_name,
                latitude,
                longitude,
                category_id,
                category_name,
                category_code,
            ) in rows
        ]

    async def list_pending_destinations(self, *, limit: int) -> builtins.list[Destination]:
        rows = await self.session.scalars(
            select(DestinationModel)
            .where(DestinationModel.status == RecordStatus.PENDING.value)
            .order_by(DestinationModel.created_at, DestinationModel.id)
            .limit(limit)
        )
        return [await self._to_destination(row) for row in rows]

    async def list_pending_facilities_for_approved_destinations(self, *, limit: int) -> builtins.list[Facility]:
        rows = await self.session.scalars(
            select(FacilityModel)
            .join(DestinationFacilityModel, DestinationFacilityModel.facility_id == FacilityModel.id)
            .join(DestinationModel, DestinationModel.id == DestinationFacilityModel.destination_id)
            .where(
                FacilityModel.status == RecordStatus.PENDING.value,
                DestinationModel.status == RecordStatus.APPROVED.value,
            )
            .distinct()
            .order_by(FacilityModel.created_at, FacilityModel.id)
            .limit(limit)
        )
        return [await self._to_facility(row) for row in rows]

    async def has_approved_destination(self, facility_id: UUID) -> bool:
        hit = await self.session.scalar(
            select(DestinationFacilityModel.destination_id)
            .join(DestinationModel, DestinationModel.id == DestinationFacilityModel.destination_id)
            .where(
                DestinationFacilityModel.facility_id == facility_id,
                DestinationModel.status == RecordStatus.APPROVED.value,
            )
            .limit(1)
        )
        return hit is not None

    async def get_destination_indexing_context(self, destination_id: UUID) -> DestinationIndexingContext:
        destination = await self.get_destination(destination_id)
        categories: list[Category] = []
        if destination.category_ids:
            cat_rows = await self.session.scalars(
                select(CategoryModel).where(CategoryModel.id.in_(destination.category_ids))
            )
            categories = [self._to_category(row) for row in cat_rows]
        source_references = await self.list_source_references(destination_id=destination.id, facility_id=None)
        return DestinationIndexingContext(
            destination=destination,
            categories=categories,
            source_references=source_references,
        )

    async def get_facility_indexing_context(self, facility_id: UUID) -> FacilityIndexingContext:
        facility = await self.get_facility(facility_id)
        categories: list[Category] = []
        if facility.category_ids:
            cat_rows = await self.session.scalars(
                select(CategoryModel).where(CategoryModel.id.in_(facility.category_ids))
            )
            categories = [self._to_category(row) for row in cat_rows]
        source_references = await self.list_source_references(destination_id=None, facility_id=facility.id)
        link_rows = await self.session.scalars(
            select(DestinationFacilityModel)
            .join(DestinationModel, DestinationModel.id == DestinationFacilityModel.destination_id)
            .where(
                DestinationFacilityModel.facility_id == facility.id,
                DestinationModel.status == RecordStatus.APPROVED.value,
            )
        )
        approved_links = [
            DestinationFacility(
                destination_id=row.destination_id,
                facility_id=row.facility_id,
                distance_meters=row.distance_meters,
                distance_type=row.distance_type,
            )
            for row in link_rows
        ]
        return FacilityIndexingContext(
            facility=facility,
            categories=categories,
            source_references=source_references,
            approved_destination_links=approved_links,
        )

    async def get_destination_nested_json(self, destination_id: UUID) -> dict[str, Any]:
        sql = text(
            """
            SELECT jsonb_build_object(
                'id', d.id::text,
                'name', d.name,
                'gn_identifier', d.gn_identifier,
                'status', d.status,
                'latitude', d.latitude,
                'longitude', d.longitude,
                'description', d.description,
                'payload', d.payload,
                'facilities', COALESCE(
                    jsonb_agg(
                        DISTINCT jsonb_build_object(
                            'id', f.id::text,
                            'name', f.name,
                            'status', f.status,
                            'distance_meters', df.distance_meters,
                            'distance_type', df.distance_type,
                            'details', f.details,
                            'payload', f.payload
                        )
                    ) FILTER (WHERE f.id IS NOT NULL),
                    '[]'::jsonb
                )
            ) AS nested
            FROM destinations d
            LEFT JOIN destination_facilities df ON df.destination_id = d.id
            LEFT JOIN facilities f ON f.id = df.facility_id
            WHERE d.id = :destination_id
            GROUP BY d.id
            """
        )
        result = await self.session.scalar(sql, {"destination_id": destination_id})
        if result is None:
            raise RegistryRecordNotFound()
        return dict(result)

    async def upsert_embeddings(
        self,
        *,
        entity_type: str,
        entity_id: UUID,
        embeddings: Sequence[GeneratedEmbedding],
    ) -> None:
        if not embeddings:
            return
        values = [
            {
                "id": uuid4(),
                "entity_type": entity_type,
                "entity_id": entity_id,
                "property_name": emb.property_name,
                "embedding_type": emb.embedding_type.value,
                "model_name": emb.model_name,
                "embedding": emb.vector,
            }
            for emb in embeddings
        ]
        stmt = pg_insert(RegistryEmbeddingModel).values(values)
        stmt = stmt.on_conflict_do_update(
            constraint="uq_registry_embeddings_key",
            set_={
                "model_name": stmt.excluded.model_name,
                "embedding": stmt.excluded.embedding,
                "updated_at": func.now(),
            },
        )
        await self.session.execute(stmt)
