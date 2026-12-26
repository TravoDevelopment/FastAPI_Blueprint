"""Repository port for PreferredFeature entities."""

from abc import ABC, abstractmethod
from uuid import UUID

from app.modules.user_profile.domain.entities import PreferredFeature


class PreferredFeatureRepository(ABC):
    @abstractmethod
    async def add(self, feature: PreferredFeature) -> None:
        """Store one selected subcategory."""

    @abstractmethod
    async def get(self, feature_id: UUID) -> PreferredFeature:
        """Load a selected feature; raises PreferredFeatureNotFound if missing."""

    @abstractmethod
    async def list_by_preferences_id(self, preferences_id: UUID) -> list[PreferredFeature]:
        """List selected subcategories for a preferences record."""

    @abstractmethod
    async def exists(self, preferences_id: UUID, subcategory_ref: UUID) -> bool:
        """Check duplicate selection."""

    @abstractmethod
    async def delete(self, feature_id: UUID) -> None:
        """Remove a selected subcategory."""

    @abstractmethod
    async def delete_by_preferences_id(self, preferences_id: UUID) -> None:
        """Remove all selected subcategories for a preferences record."""
