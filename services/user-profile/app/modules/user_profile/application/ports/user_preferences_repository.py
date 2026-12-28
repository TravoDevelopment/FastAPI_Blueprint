"""Repository port for UserPreferences entities."""

from abc import ABC, abstractmethod
from uuid import UUID

from app.modules.user_profile.domain.entities import UserPreferences


class UserPreferencesRepository(ABC):
    @abstractmethod
    async def get_by_profile_id(self, profile_id: UUID) -> UserPreferences:
        """Load the profile's preferences; raises PreferencesNotFound if missing."""

    @abstractmethod
    async def exists_by_profile_id(self, profile_id: UUID) -> bool:
        """Return True if preferences already exist for this profile."""

    @abstractmethod
    async def add(self, preferences: UserPreferences) -> None:
        """Store a preferences record."""

    @abstractmethod
    async def update(self, preferences: UserPreferences) -> None:
        """Persist preference changes."""

    @abstractmethod
    async def delete(self, preferences_id: UUID) -> None:
        """Remove preferences and owned preferred features."""
