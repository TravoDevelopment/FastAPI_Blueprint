"""
POLICIES: EVERY business rule of the search module, in one file.

A policy is a CHECK: it answers "is this allowed?" and raises a domain error if not.
    - It never changes anything (changes are entity methods).
    - It never touches the database: a fact it needs (e.g. "is this code taken?") is passed in.

Who calls them: the entity methods (entities.py), as their first line. So every change of a
search is checked, and a rule cannot be skipped.

    ensure_can_archive(search)             -> raises if it is already archived
    ensure_code_is_free(code, taken=True)      -> raises SearchCodeTaken
"""

from typing import TYPE_CHECKING

from app.modules.search.domain.exceptions import InvalidSearchState, SearchCodeTaken
from app.modules.search.domain.value_objects import SearchCode, SearchStatus

if TYPE_CHECKING:  # type hints only: entities.py imports this file, so no runtime import back
    from app.modules.search.domain.entities import Search


def ensure_code_is_free(code: SearchCode, *, taken: bool) -> None:
    """The code must be unique. The use case asks the repository and passes `taken`."""
    if taken:
        raise SearchCodeTaken(f"Code {code.value} is already used")


def ensure_is_active(search: "Search", *, action: str) -> None:
    """An archived search cannot be changed (restore it first)."""
    if search.status is not SearchStatus.ACTIVE:
        raise InvalidSearchState(f"Cannot {action} an archived search; restore it first")


def ensure_can_archive(search: "Search") -> None:
    """A search cannot be archived twice."""
    if search.status is SearchStatus.ARCHIVED:
        raise InvalidSearchState("The search is already archived")


def ensure_can_restore(search: "Search") -> None:
    """Only an archived search can be restored."""
    if search.status is not SearchStatus.ARCHIVED:
        raise InvalidSearchState("Only an archived search can be restored")


def ensure_can_delete(search: "Search") -> None:
    """Only an archived search can be deleted (archive it first)."""
    if search.status is not SearchStatus.ARCHIVED:
        raise InvalidSearchState("Archive the search before deleting it")
