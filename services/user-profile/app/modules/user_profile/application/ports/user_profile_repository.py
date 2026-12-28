"""Repository port for UserProfile entities."""

from abc import ABC, abstractmethod
from uuid import UUID

from app.modules.user_profile.domain.entities import UserProfile


class UserProfileRepository(ABC):
    @abstractmethod
    async def add(self, profile: UserProfile) -> None:
        """Store a new profile."""

    @abstractmethod
    async def get(self, profile_id: UUID) -> UserProfile:
        """Load by ID; raises ProfileNotFound if missing."""

    @abstractmethod
    async def get_by_identity_user_id(self, identity_user_id: UUID) -> UserProfile:
        """Load by Identity Service user ID; raises ProfileNotFound if missing."""

    @abstractmethod
    async def exists_by_identity_user_id(self, identity_user_id: UUID) -> bool:
        """Return True if a profile already exists for this identity user."""

    @abstractmethod
    async def exists(self, profile_id: UUID) -> bool:
        """Return True if a profile exists by ID."""

    @abstractmethod
    async def update(self, profile: UserProfile) -> None:
        """Persist profile changes."""

    @abstractmethod
    async def delete(self, profile_id: UUID) -> None:
        """Remove a profile; raises ProfileNotFound if missing."""
