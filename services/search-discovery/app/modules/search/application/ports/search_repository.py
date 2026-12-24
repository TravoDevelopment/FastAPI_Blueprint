"""
PORT (interface): what the use cases need from storage, without saying HOW it is stored.

The use cases only know this abstract class. Two classes implement it:
- `SqlAlchemySearchRepository` (infrastructure/persistence/): the real database, used by the app;
- `FakeSearchRepository` (tests/unit/search/fakes.py): a dict in memory, used by unit tests.

To add a query: add an abstract method here, then implement it in both classes.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from uuid import UUID

from app.modules.search.domain.entities import Search
from app.modules.search.domain.value_objects import SearchCode, SearchStatus


@dataclass(frozen=True, slots=True)
class SearchPage:
    """One page of a list: the search on the page and how many there are in total."""

    items: list[Search]
    total: int


class SearchRepository(ABC):
    @abstractmethod
    async def add(self, search: Search) -> None:
        """Stores a new search."""

    @abstractmethod
    async def get(self, search_id: UUID) -> Search:
        """Loads one search; raises `SearchNotFound` if the id does not exist."""

    @abstractmethod
    async def list(self, *, status: SearchStatus | None, offset: int, limit: int) -> SearchPage:
        """One page of search sorted by name, optionally only those with `status`."""

    @abstractmethod
    async def update(self, search: Search) -> None:
        """Saves the changes of an existing search."""

    @abstractmethod
    async def delete(self, search_id: UUID) -> None:
        """Deletes one search; raises `SearchNotFound` if the id does not exist."""

    @abstractmethod
    async def code_exists(self, code: SearchCode, *, except_id: UUID | None = None) -> bool:
        """True if another search (not `except_id`) already uses this code (the fact the policy needs)."""
