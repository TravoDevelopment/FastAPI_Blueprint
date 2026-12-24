"""
USE CASES: the STEPS of each user action. No rules here (they are in policies.py, run by the entity).

Every method follows the same steps:
    1. turn the input into value objects   (they check the format: 422)
    2. load the search               (repository: 404)
    3. fetch the facts a rule needs         (e.g. "is this code taken?")
    4. call ONE entity method               (it checks its rule: 409, then changes the data)
    5. save                                  (repository)
    6. publish the events                    (sent only after the commit)

A use case receives plain values (commands, ids) and returns entities, never HTTP objects. It never
commits (the request does) and never checks roles (the router's access check does). Its dependencies
are injected by container.py, so unit tests pass in-memory fakes.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from app.modules.search.application.ports import EventPublisher, SearchPage, SearchRepository
from app.modules.search.domain.entities import Search
from app.modules.search.domain.value_objects import SearchCode, SearchName, SearchStatus

Clock = Callable[[], datetime]


def utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class CreateSearchCommand:
    """Input of `create`."""

    name: str
    code: str


@dataclass(frozen=True, slots=True)
class UpdateSearchCommand:
    """Input of `update`: only the fields that are not None change."""

    name: str | None = None
    code: str | None = None


class SearchUseCases:
    def __init__(self, repository: SearchRepository, events: EventPublisher, clock: Clock = utc_now) -> None:
        self.repository = repository
        self.events = events
        self.clock = clock  # injected so tests can fix the time

    async def create(self, command: CreateSearchCommand) -> Search:
        name, code = SearchName(command.name), SearchCode(command.code)  # 1. value objects
        taken = await self.repository.code_exists(code)  # 3. fact
        search = Search.create(name=name, code=code, code_taken=taken, at=self.clock())  # 4. entity
        await self.repository.add(search)  # 5. save
        self.events.publish_after_commit(search.pull_events())  # 6. events
        return search

    async def get(self, search_id: UUID) -> Search:
        return await self.repository.get(search_id)

    async def list(self, *, status: SearchStatus | None, offset: int, limit: int) -> SearchPage:
        return await self.repository.list(status=status, offset=offset, limit=limit)

    async def update(self, search_id: UUID, command: UpdateSearchCommand) -> Search:
        search = await self.repository.get(search_id)  # 2. load
        now = self.clock()
        if command.name is not None:
            search.rename(SearchName(command.name), at=now)  # 4. entity
        if command.code is not None:
            code = SearchCode(command.code)
            taken = await self.repository.code_exists(code, except_id=search.id)  # 3. fact
            search.change_code(code, code_taken=taken, at=now)  # 4. entity
        return await self._save(search)

    async def archive(self, search_id: UUID) -> Search:
        search = await self.repository.get(search_id)
        search.archive(at=self.clock())
        return await self._save(search)

    async def restore(self, search_id: UUID) -> Search:
        search = await self.repository.get(search_id)
        search.restore(at=self.clock())
        return await self._save(search)

    async def delete(self, search_id: UUID) -> None:
        search = await self.repository.get(search_id)
        search.delete()  # the rule: archived first
        await self.repository.delete(search_id)

    async def _save(self, search: Search) -> Search:
        await self.repository.update(search)  # 5. save
        self.events.publish_after_commit(search.pull_events())  # 6. events
        return search
