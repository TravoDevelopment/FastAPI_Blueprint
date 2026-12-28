"""SQLAlchemy adapter for UserProfileRepository."""

from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.user_profile.application.ports import UserProfileRepository
from app.modules.user_profile.domain.entities import UserProfile
from app.modules.user_profile.domain.exceptions import ProfileAlreadyExists, ProfileNotFound
from app.modules.user_profile.domain.value_objects import ProfileName
from app.modules.user_profile.infrastructure.persistence.models import UserProfileModel


class SqlAlchemyUserProfileRepository(UserProfileRepository):
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add(self, profile: UserProfile) -> None:
        row = UserProfileModel(
            id=profile.id,
            identity_user_id=profile.identity_user_id,
            first_name=profile.first_name.value if profile.first_name is not None else None,
            last_name=profile.last_name.value if profile.last_name is not None else None,
            version=1,
        )
        self.session.add(row)
        await self._flush(profile.identity_user_id)
        profile.created_at, profile.updated_at = row.created_at, row.updated_at

    async def get(self, profile_id: UUID) -> UserProfile:
        row = await self.session.get(UserProfileModel, profile_id, populate_existing=True)
        if row is None:
            raise ProfileNotFound()
        return self._to_entity(row)

    async def get_by_identity_user_id(self, identity_user_id: UUID) -> UserProfile:
        row = await self.session.scalar(
            select(UserProfileModel).where(UserProfileModel.identity_user_id == identity_user_id)
        )
        if row is None:
            raise ProfileNotFound()
        return self._to_entity(row)

    async def exists_by_identity_user_id(self, identity_user_id: UUID) -> bool:
        return (
            await self.session.scalar(
                select(UserProfileModel.id).where(UserProfileModel.identity_user_id == identity_user_id).limit(1)
            )
            is not None
        )

    async def exists(self, profile_id: UUID) -> bool:
        return (
            await self.session.scalar(select(UserProfileModel.id).where(UserProfileModel.id == profile_id).limit(1))
            is not None
        )

    async def update(self, profile: UserProfile) -> None:
        row = await self.session.get(UserProfileModel, profile.id)
        if row is None:
            raise ProfileNotFound()
        row.first_name = profile.first_name.value if profile.first_name is not None else None
        row.last_name = profile.last_name.value if profile.last_name is not None else None
        row.version += 1
        await self._flush(profile.identity_user_id)
        await self.session.refresh(row, attribute_names=["updated_at"])
        profile.updated_at = row.updated_at

    async def delete(self, profile_id: UUID) -> None:
        result = await self.session.execute(delete(UserProfileModel).where(UserProfileModel.id == profile_id))
        if result.rowcount == 0:  # type: ignore[attr-defined]
            raise ProfileNotFound()

    async def _flush(self, identity_user_id: UUID) -> None:
        try:
            await self.session.flush()
        except IntegrityError as exc:
            raise ProfileAlreadyExists(f"Profile already exists for identity user {identity_user_id}") from exc

    @staticmethod
    def _to_entity(row: UserProfileModel) -> UserProfile:
        return UserProfile(
            id=row.id,
            identity_user_id=row.identity_user_id,
            first_name=ProfileName(row.first_name) if row.first_name is not None else None,
            last_name=ProfileName(row.last_name) if row.last_name is not None else None,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )
