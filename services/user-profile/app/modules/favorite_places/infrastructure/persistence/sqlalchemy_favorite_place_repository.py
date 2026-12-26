"""SQLAlchemy adapter for FavoritePlaceRepository."""

from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.favorite_places.application.ports import FavoritePlacePage, FavoritePlaceRepository
from app.modules.favorite_places.domain.entities import FavoritePlace
from app.modules.favorite_places.domain.exceptions import FavoritePlaceAlreadyExists, FavoritePlaceNotFound
from app.modules.favorite_places.domain.value_objects import PlaceType
from app.modules.favorite_places.infrastructure.persistence.models import FavoritePlaceModel


class SqlAlchemyFavoritePlaceRepository(FavoritePlaceRepository):
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, favorite: FavoritePlace) -> None:
        row = FavoritePlaceModel(
            id=favorite.id,
            profile_id=favorite.profile_id,
            place_type=favorite.place_type.value,
            place_ref=favorite.place_ref,
        )
        self.session.add(row)
        try:
            await self.session.flush()
        except IntegrityError as exc:
            raise FavoritePlaceAlreadyExists(
                f"{favorite.place_type.value.capitalize()} {favorite.place_ref} is already saved"
            ) from exc
        favorite.created_at = row.created_at

    async def get(self, favorite_id: UUID) -> FavoritePlace:
        row = await self.session.get(FavoritePlaceModel, favorite_id, populate_existing=True)
        if row is None:
            raise FavoritePlaceNotFound()
        return self._to_entity(row)

    async def list_by_profile_id(self, profile_id: UUID, *, offset: int, limit: int) -> FavoritePlacePage:
        total = await self.session.scalar(
            select(func.count()).select_from(FavoritePlaceModel).where(FavoritePlaceModel.profile_id == profile_id)
        )
        rows = await self.session.scalars(
            select(FavoritePlaceModel)
            .where(FavoritePlaceModel.profile_id == profile_id)
            .order_by(FavoritePlaceModel.created_at.desc(), FavoritePlaceModel.id)
            .offset(offset)
            .limit(limit)
        )
        return FavoritePlacePage(items=[self._to_entity(row) for row in rows], total=total or 0)

    async def exists(self, profile_id: UUID, place_type: PlaceType, place_ref: UUID) -> bool:
        return (
            await self.session.scalar(
                select(FavoritePlaceModel.id)
                .where(
                    FavoritePlaceModel.profile_id == profile_id,
                    FavoritePlaceModel.place_type == place_type.value,
                    FavoritePlaceModel.place_ref == place_ref,
                )
                .limit(1)
            )
            is not None
        )

    async def count_by_profile_id(self, profile_id: UUID) -> int:
        total = await self.session.scalar(
            select(func.count()).select_from(FavoritePlaceModel).where(FavoritePlaceModel.profile_id == profile_id)
        )
        return total or 0

    async def delete(self, favorite_id: UUID) -> None:
        result = await self.session.execute(delete(FavoritePlaceModel).where(FavoritePlaceModel.id == favorite_id))
        if result.rowcount == 0:  # type: ignore[attr-defined]
            raise FavoritePlaceNotFound()

    @staticmethod
    def _to_entity(row: FavoritePlaceModel) -> FavoritePlace:
        return FavoritePlace(
            id=row.id,
            profile_id=row.profile_id,
            place_type=PlaceType(row.place_type),
            place_ref=row.place_ref,
            created_at=row.created_at,
        )
