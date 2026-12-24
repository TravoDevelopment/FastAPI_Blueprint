"""
VALUE OBJECTS: small values that check and clean themselves when they are created.

If the input is wrong they raise, so an invalid name or code can never exist anywhere in the code and no
other layer has to check it again. They cannot be changed after creation (`frozen=True`).

    SearchName("  Blue   pen ").value  ->  "Blue pen"     (extra spaces removed)
    SearchName("ab")                    ->  raises InvalidSearchName
    SearchCode(" itm-001 ").value       ->  "ITM-001"      (trimmed, upper case)
    SearchCode("ITM 001")               ->  raises InvalidSearchCode (space not allowed)

`SearchStatus` lists the states a search can be in; the entity decides which changes are allowed.
"""

import re
from dataclasses import dataclass
from enum import StrEnum

from app.modules.search.domain.exceptions import InvalidSearchCode, InvalidSearchName

NAME_MIN_LENGTH = 3
NAME_MAX_LENGTH = 120
CODE_MAX_LENGTH = 20
CODE_PATTERN = re.compile(r"^[A-Z0-9][A-Z0-9-]{1,19}$")  # 2-20 chars: letters, digits, dashes


class SearchStatus(StrEnum):
    ACTIVE = "active"
    ARCHIVED = "archived"


@dataclass(frozen=True, slots=True)
class SearchName:
    value: str

    def __post_init__(self) -> None:
        cleaned = " ".join(self.value.split())  # 1. clean: trim and collapse spaces
        if not NAME_MIN_LENGTH <= len(cleaned) <= NAME_MAX_LENGTH:  # 2. check the rule
            raise InvalidSearchName(f"Name must contain {NAME_MIN_LENGTH}-{NAME_MAX_LENGTH} characters")
        object.__setattr__(self, "value", cleaned)  # 3. keep the cleaned value


@dataclass(frozen=True, slots=True)
class SearchCode:
    value: str

    def __post_init__(self) -> None:
        cleaned = self.value.strip().upper()
        if not CODE_PATTERN.match(cleaned):
            raise InvalidSearchCode("Code must be 2-20 letters, digits or dashes, e.g. ITM-001")
        object.__setattr__(self, "value", cleaned)
