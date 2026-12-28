from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.modules.discovery.domain.value_objects import GNBoundary, GNSuggestion


@dataclass(frozen=True, slots=True)
class GnDivisionGroupSummary:
    """Summary of one balanced group of Sri Lanka GN divisions."""

    group_index: int
    group_name: str
    division_count: int
    gn_identifiers: tuple[str, ...]
    sample_names: tuple[str, ...]
    districts: tuple[str, ...] = ()


class GnDivisionRepository(ABC):
    @abstractmethod
    async def count_divisions(self) -> int: ...

    @abstractmethod
    async def list_groups(self) -> list[GnDivisionGroupSummary]: ...

    @abstractmethod
    async def search_divisions(self, query: str, *, limit: int = 15) -> list[GNSuggestion]: ...

    @abstractmethod
    async def get_boundary_by_identifier(self, identifier: str) -> GNBoundary | None: ...
