"""SQLAlchemy adapter for UserPreferencesRepository."""

from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.user_profile.application.ports import UserPreferencesRepository
from app.modules.user_profile.domain.entities import UserPreferences
from app.modules.user_profile.domain.exceptions import PreferencesAlreadyExists, PreferencesNotFound
from app.modules.user_profile.domain.value_objects import AccommodationPreference, TransportationPreference
from app.modules.user_profile.infrastructure.persistence.models import UserPreferencesModel


class SqlAlchemyUserPreferencesRepository(UserPreferencesRepository):
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_profile_id(self, profile_id: UUID) -> UserPreferences:
        row = await self.session.scalar(
            select(UserPreferencesModel).where(UserPreferencesModel.profile_id == profile_id)
        )
        if row is None:
            raise PreferencesNotFound()
        return self._to_entity(row)

    async def exists_by_profile_id(self, profile_id: UUID) -> bool:
        return (
            await self.session.scalar(
                select(UserPreferencesModel.id).where(UserPreferencesModel.profile_id == profile_id).limit(1)
            )
            is not None
        )

    async def add(self, preferences: UserPreferences) -> None:
        row = UserPreferencesModel(
            id=preferences.id,
            profile_id=preferences.profile_id,
            preferred_transportation=(
                list(preferences.preferred_transportation.values)
                if preferences.preferred_transportation is not None
                else None
            ),
            preferred_accommodation=(
                list(preferences.preferred_accommodation.values)
                if preferences.preferred_accommodation is not None
                else None
            ),
            version=1,
        )
        self.session.add(row)
        try:
            await self.session.flush()
        except IntegrityError as exc:
            raise PreferencesAlreadyExists(f"Preferences already exist for profile {preferences.profile_id}") from exc
        preferences.created_at, preferences.updated_at = row.created_at, row.updated_at

    async def update(self, preferences: UserPreferences) -> None:
        row = await self.session.get(UserPreferencesModel, preferences.id)
        if row is None:
            raise PreferencesNotFound()
        row.preferred_transportation = (
            list(preferences.preferred_transportation.values)
            if preferences.preferred_transportation is not None
            else None
        )
        row.preferred_accommodation = (
            list(preferences.preferred_accommodation.values)
            if preferences.preferred_accommodation is not None
            else None
        )
        row.version += 1
        await self.session.flush()
        await self.session.refresh(row, attribute_names=["updated_at"])
        preferences.updated_at = row.updated_at

    async def delete(self, preferences_id: UUID) -> None:
        result = await self.session.execute(
            delete(UserPreferencesModel).where(UserPreferencesModel.id == preferences_id)
        )
        if result.rowcount == 0:  # type: ignore[attr-defined]
            raise PreferencesNotFound()

    @staticmethod
    def _to_entity(row: UserPreferencesModel) -> UserPreferences:
        return UserPreferences(
            id=row.id,
            profile_id=row.profile_id,
            preferred_transportation=(
                TransportationPreference(row.preferred_transportation)
                if row.preferred_transportation is not None
                else None
            ),
            preferred_accommodation=(
                AccommodationPreference(row.preferred_accommodation)
                if row.preferred_accommodation is not None
                else None
            ),
            created_at=row.created_at,
            updated_at=row.updated_at,
        )
