"""SQLAlchemy adapter for PreferredFeatureRepository."""

from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.user_profile.application.ports import PreferredFeatureRepository
from app.modules.user_profile.domain.entities import PreferredFeature
from app.modules.user_profile.domain.exceptions import PreferredFeatureAlreadySelected, PreferredFeatureNotFound
from app.modules.user_profile.domain.value_objects import SubcategoryReference
from app.modules.user_profile.infrastructure.persistence.models import PreferredFeatureModel


class SqlAlchemyPreferredFeatureRepository(PreferredFeatureRepository):
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, feature: PreferredFeature) -> None:
        row = PreferredFeatureModel(
            id=feature.id,
            preferences_id=feature.preferences_id,
            subcategory_ref=feature.subcategory_ref.value,
        )
        self.session.add(row)
        try:
            await self.session.flush()
        except IntegrityError as exc:
            raise PreferredFeatureAlreadySelected(
                f"Subcategory {feature.subcategory_ref.value} is already selected for preferences {feature.preferences_id}"
            ) from exc
        feature.created_at = row.created_at

    async def get(self, feature_id: UUID) -> PreferredFeature:
        row = await self.session.get(PreferredFeatureModel, feature_id, populate_existing=True)
        if row is None:
            raise PreferredFeatureNotFound()
        return self._to_entity(row)

    async def list_by_preferences_id(self, preferences_id: UUID) -> list[PreferredFeature]:
        rows = await self.session.scalars(
            select(PreferredFeatureModel)
            .where(PreferredFeatureModel.preferences_id == preferences_id)
            .order_by(PreferredFeatureModel.created_at, PreferredFeatureModel.id)
        )
        return [self._to_entity(row) for row in rows]

    async def exists(self, preferences_id: UUID, subcategory_ref: UUID) -> bool:
        return (
            await self.session.scalar(
                select(PreferredFeatureModel.id)
                .where(
                    PreferredFeatureModel.preferences_id == preferences_id,
                    PreferredFeatureModel.subcategory_ref == subcategory_ref,
                )
                .limit(1)
            )
            is not None
        )

    async def delete(self, feature_id: UUID) -> None:
        result = await self.session.execute(delete(PreferredFeatureModel).where(PreferredFeatureModel.id == feature_id))
        if result.rowcount == 0:  # type: ignore[attr-defined]
            raise PreferredFeatureNotFound()

    async def delete_by_preferences_id(self, preferences_id: UUID) -> None:
        await self.session.execute(
            delete(PreferredFeatureModel).where(PreferredFeatureModel.preferences_id == preferences_id)
        )

    @staticmethod
    def _to_entity(row: PreferredFeatureModel) -> PreferredFeature:
        return PreferredFeature(
            id=row.id,
            preferences_id=row.preferences_id,
            subcategory_ref=SubcategoryReference(row.subcategory_ref),
            created_at=row.created_at,
        )
