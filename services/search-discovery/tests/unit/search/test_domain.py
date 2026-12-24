"""
DOMAIN TESTS: the rules on their own. Fast: no database, no HTTP.

    Value objects -> format checks on one value
    Policies      -> every business rule, tested directly
    Entity        -> each method runs its rule, changes the data and records its event
"""

from datetime import UTC, datetime

import pytest

from app.modules.search.domain.entities import Search
from app.modules.search.domain.exceptions import (
    InvalidSearchCode,
    InvalidSearchName,
    InvalidSearchState,
    SearchCodeTaken,
)
from app.modules.search.domain.policies import (
    ensure_can_archive,
    ensure_can_delete,
    ensure_can_restore,
    ensure_code_is_free,
    ensure_is_active,
)
from app.modules.search.domain.value_objects import NAME_MAX_LENGTH, SearchCode, SearchName, SearchStatus

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


def _new() -> Search:
    return Search.create(name=SearchName("Blue pen"), code=SearchCode("ITM-001"), code_taken=False, at=NOW)


def _archived() -> Search:
    search = _new()
    search.archive(at=NOW)
    return search


# --- Value objects: format checks ------------------------------------------------------------------


def test_name_removes_extra_spaces() -> None:
    assert SearchName("  Blue   pen ").value == "Blue pen"


@pytest.mark.parametrize("raw", ["ab", "   ", "x" * (NAME_MAX_LENGTH + 1)])
def test_name_must_be_3_to_120_characters(raw: str) -> None:
    with pytest.raises(InvalidSearchName):
        SearchName(raw)


def test_code_is_trimmed_and_upper_case() -> None:
    assert SearchCode(" itm-001 ").value == "ITM-001"


@pytest.mark.parametrize("raw", ["A", "ITM 001", "-ITM", "ITM_001", "X" * 21])
def test_code_must_be_2_to_20_letters_digits_or_dashes(raw: str) -> None:
    with pytest.raises(InvalidSearchCode):
        SearchCode(raw)


# --- Policies: every business rule, on its own -----------------------------------------------------


def test_policy_code_must_be_free() -> None:
    ensure_code_is_free(SearchCode("ITM-001"), taken=False)
    with pytest.raises(SearchCodeTaken):
        ensure_code_is_free(SearchCode("ITM-001"), taken=True)


def test_policy_only_an_active_search_can_change() -> None:
    ensure_is_active(_new(), action="rename")
    with pytest.raises(InvalidSearchState):
        ensure_is_active(_archived(), action="rename")


def test_policy_cannot_archive_twice() -> None:
    ensure_can_archive(_new())
    with pytest.raises(InvalidSearchState):
        ensure_can_archive(_archived())


def test_policy_only_an_archived_search_can_be_restored() -> None:
    ensure_can_restore(_archived())
    with pytest.raises(InvalidSearchState):
        ensure_can_restore(_new())


def test_policy_only_an_archived_search_can_be_deleted() -> None:
    ensure_can_delete(_archived())
    with pytest.raises(InvalidSearchState):
        ensure_can_delete(_new())


# --- Entity: each method = rule -> change -> event -------------------------------------------------


def test_create_makes_an_active_search_and_records_created() -> None:
    search = _new()
    assert search.status is SearchStatus.ACTIVE
    assert [e.name for e in search.pull_events()] == ["SearchCreated"]
    assert search.pull_events() == []  # pulled events are cleared


def test_create_runs_the_unique_code_rule() -> None:
    with pytest.raises(SearchCodeTaken):
        Search.create(name=SearchName("Blue pen"), code=SearchCode("ITM-001"), code_taken=True, at=NOW)


def test_archive_changes_the_status_and_records_archived() -> None:
    search = _archived()
    assert search.status is SearchStatus.ARCHIVED
    assert [e.name for e in search.pull_events()] == ["SearchCreated", "SearchArchived"]


def test_restore_makes_it_active_again() -> None:
    search = _archived()
    search.restore(at=NOW)
    assert search.status is SearchStatus.ACTIVE


def test_methods_refuse_what_the_rules_refuse() -> None:
    archived = _archived()
    with pytest.raises(InvalidSearchState):
        archived.rename(SearchName("Red pen"), at=NOW)
    with pytest.raises(InvalidSearchState):
        archived.change_code(SearchCode("ITM-002"), code_taken=False, at=NOW)
    with pytest.raises(InvalidSearchState):
        _new().delete()
    with pytest.raises(SearchCodeTaken):
        _new().change_code(SearchCode("ITM-002"), code_taken=True, at=NOW)
