"""
USE-CASE TESTS: the steps of each use case, with in-memory fakes instead of the database and the broker.
"""

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.modules.search.application.use_cases import CreateSearchCommand, UpdateSearchCommand, SearchUseCases
from app.modules.search.domain.exceptions import InvalidSearchState, SearchCodeTaken, SearchNotFound
from app.modules.search.domain.value_objects import SearchStatus
from tests.unit.search.fakes import FakeEventPublisher, FakeSearchRepository

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


@pytest.fixture
def repo() -> FakeSearchRepository:
    return FakeSearchRepository()


@pytest.fixture
def events() -> FakeEventPublisher:
    return FakeEventPublisher()


@pytest.fixture
def use_cases(repo: FakeSearchRepository, events: FakeEventPublisher) -> SearchUseCases:
    return SearchUseCases(repo, events, clock=lambda: NOW)  # fixed clock: predictable timestamps


async def test_create_saves_and_publishes_created(
    use_cases: SearchUseCases, repo: FakeSearchRepository, events: FakeEventPublisher
) -> None:
    search = await use_cases.create(CreateSearchCommand(name=" Blue  pen ", code="itm-001"))
    assert (search.name.value, search.code.value) == ("Blue pen", "ITM-001")
    assert search.id in repo.rows
    assert events.names == ["SearchCreated"]


async def test_create_refuses_a_taken_code(use_cases: SearchUseCases, repo: FakeSearchRepository) -> None:
    await use_cases.create(CreateSearchCommand(name="Blue pen", code="ITM-001"))
    with pytest.raises(SearchCodeTaken):
        await use_cases.create(CreateSearchCommand(name="Red pen", code="itm-001"))
    assert len(repo.rows) == 1  # nothing saved


async def test_get_an_unknown_id_is_not_found(use_cases: SearchUseCases) -> None:
    with pytest.raises(SearchNotFound):
        await use_cases.get(uuid4())


async def test_list_filters_by_status_and_paginates(use_cases: SearchUseCases) -> None:
    for name, code in [("Pencil", "ITM-003"), ("Blue pen", "ITM-001"), ("Marker", "ITM-002")]:
        await use_cases.create(CreateSearchCommand(name=name, code=code))
    page = await use_cases.list(status=None, offset=0, limit=2)
    assert [x.name.value for x in page.items] == ["Blue pen", "Marker"]
    assert page.total == 3
    archived = await use_cases.list(status=SearchStatus.ARCHIVED, offset=0, limit=10)
    assert archived.total == 0


async def test_update_changes_only_the_fields_sent(use_cases: SearchUseCases) -> None:
    search = await use_cases.create(CreateSearchCommand(name="Blue pen", code="ITM-001"))
    updated = await use_cases.update(search.id, UpdateSearchCommand(name="Red pen"))
    assert (updated.name.value, updated.code.value) == ("Red pen", "ITM-001")


async def test_update_may_keep_its_own_code_but_not_take_another(use_cases: SearchUseCases) -> None:
    first = await use_cases.create(CreateSearchCommand(name="Blue pen", code="ITM-001"))
    await use_cases.create(CreateSearchCommand(name="Red pen", code="ITM-002"))
    await use_cases.update(first.id, UpdateSearchCommand(code="ITM-001"))  # its own code: fine
    with pytest.raises(SearchCodeTaken):
        await use_cases.update(first.id, UpdateSearchCommand(code="ITM-002"))


async def test_archived_search_cannot_be_updated(use_cases: SearchUseCases) -> None:
    search = await use_cases.create(CreateSearchCommand(name="Blue pen", code="ITM-001"))
    await use_cases.archive(search.id)
    with pytest.raises(InvalidSearchState):  # the policy, run by the entity method, reached through the use case
        await use_cases.update(search.id, UpdateSearchCommand(name="Red pen"))


async def test_archive_publishes_archived(use_cases: SearchUseCases, events: FakeEventPublisher) -> None:
    search = await use_cases.create(CreateSearchCommand(name="Blue pen", code="ITM-001"))
    archived = await use_cases.archive(search.id)
    assert archived.status is SearchStatus.ARCHIVED
    assert events.names == ["SearchCreated", "SearchArchived"]


async def test_delete_needs_archive_first(use_cases: SearchUseCases, repo: FakeSearchRepository) -> None:
    search = await use_cases.create(CreateSearchCommand(name="Blue pen", code="ITM-001"))
    with pytest.raises(InvalidSearchState):
        await use_cases.delete(search.id)
    await use_cases.archive(search.id)
    await use_cases.delete(search.id)
    assert repo.rows == {}
