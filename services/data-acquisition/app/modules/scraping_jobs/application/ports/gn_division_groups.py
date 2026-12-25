"""Port for reading grouped GN divisions from the discovery module."""

from abc import ABC, abstractmethod

from app.modules.discovery.public import GnDivisionGroupSummary


class GnDivisionGroupProvider(ABC):
    """Provides grouped Sri Lanka GN divisions for bulk schedule creation."""

    @abstractmethod
    async def list_groups(self) -> list[GnDivisionGroupSummary]:
        """Returns all GN division groups ordered by group_index."""
