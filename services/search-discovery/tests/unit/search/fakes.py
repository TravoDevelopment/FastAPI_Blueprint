"""
TEST DOUBLES: in-memory versions of the ports, so use-case tests run without a database or a broker.
They implement the same interfaces as the real adapters.
"""

from collections.abc import Sequence
from copy import deepcopy
from uuid import UUID

from app.modules.search.application.ports import EventPublisher, SearchPage, SearchRepository
from app.modules.search.domain.entities import Search
from app.modules.search.domain.events import DomainEvent
from app.modules.search.domain.exceptions import SearchNotFound
from app.modules.search.domain.value_objects import SearchCode, SearchStatus


class FakeSearchRepository(SearchRepository):
    def __init__(self) -> None:
        self.rows: dict[UUID, Search] = {}  # stands in for the table

    @staticmethod
    def _row(search: Search) -> Search:
        """A stored copy, like a database row: pending events are not stored."""
        stored = deepcopy(search)
        stored.pull_events()
        return stored

    async def add(self, search: Search) -> None:
        self.rows[search.id] = self._row(search)

    async def get(self, search_id: UUID) -> Search:
        if search_id not in self.rows:
            raise SearchNotFound()
        return deepcopy(self.rows[search_id])

    async def list(self, *, status: SearchStatus | None, offset: int, limit: int) -> SearchPage:
        matches = sorted(
            (x for x in self.rows.values() if status is None or x.status is status), key=lambda x: x.name.value
        )
        return SearchPage(items=matches[offset : offset + limit], total=len(matches))

    async def update(self, search: Search) -> None:
        if search.id not in self.rows:
            raise SearchNotFound()
        self.rows[search.id] = self._row(search)

    async def delete(self, search_id: UUID) -> None:
        if self.rows.pop(search_id, None) is None:
            raise SearchNotFound()

    async def code_exists(self, code: SearchCode, *, except_id: UUID | None = None) -> bool:
        return any(x.code == code and x.id != except_id for x in self.rows.values())


class FakeEventPublisher(EventPublisher):
    def __init__(self) -> None:
        self.published: list[DomainEvent] = []  # tests assert on this list

    def publish_after_commit(self, events: Sequence[DomainEvent]) -> None:
        self.published.extend(events)

    @property
    def names(self) -> list[str]:
        return [event.name for event in self.published]
