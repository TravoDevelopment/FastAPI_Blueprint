"""Adapter for ProfileAccess using user_profile's public application interface."""

from uuid import UUID

from app.modules.favorite_places.application.ports import ProfileAccess
from app.modules.favorite_places.domain.exceptions import ProfileNotFound
from app.modules.user_profile.public import ProfileNotFound as UserProfileNotFound
from app.modules.user_profile.public import UserProfileUseCases


class UserProfileAccessAdapter(ProfileAccess):
    """Resolves user profiles through user_profile.public without touching its ORM models."""

    def __init__(self, user_profile_use_cases: UserProfileUseCases) -> None:
        self.user_profile_use_cases = user_profile_use_cases

    async def get_profile_id_for_identity(self, identity_user_id: UUID) -> UUID:
        try:
            return await self.user_profile_use_cases.get_profile_id_for_identity(identity_user_id)
        except UserProfileNotFound as exc:
            raise ProfileNotFound() from exc

    async def profile_exists(self, profile_id: UUID) -> bool:
        return await self.user_profile_use_cases.profile_exists(profile_id)
