"""External catalog port for validating Data Acquisition subcategory references."""

from abc import ABC, abstractmethod
from uuid import UUID


class CategoryCatalog(ABC):
    @abstractmethod
    async def is_active_subcategory(self, subcategory_ref: UUID) -> bool:
        """Return True if subcategory_ref refers to an active Data Acquisition subcategory."""
