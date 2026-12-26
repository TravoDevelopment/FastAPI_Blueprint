"""Port for resolving user profiles through the user_profile module's public interface."""

from abc import ABC, abstractmethod
from uuid import UUID


class ProfileAccess(ABC):
    @abstractmethod
    async def get_profile_id_for_identity(self, identity_user_id: UUID) -> UUID:
        """Resolve an identity user ID to its profile ID; raises ProfileNotFound if missing."""

    @abstractmethod
    async def profile_exists(self, profile_id: UUID) -> bool:
        """Return True if the profile exists."""
