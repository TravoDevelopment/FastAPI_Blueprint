"""Value objects for the user_profile module."""

from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from app.modules.user_profile.domain.exceptions import (
    InvalidAccommodation,
    InvalidProfileName,
    InvalidTransportation,
)

PROFILE_NAME_MAX_LENGTH = 100

SUPPORTED_TRANSPORTATION_CODES: frozenset[str] = frozenset(
    {"train", "car", "bus", "flight", "bicycle", "walking", "ferry", "motorbike", "tuk_tuk"}
)
SUPPORTED_ACCOMMODATION_CODES: frozenset[str] = frozenset(
    {"hotel", "camping", "guesthouse", "hostel", "resort", "villa", "homestay", "apartment", "eco_lodge"}
)


@dataclass(frozen=True, slots=True)
class ProfileName:
    """Trimmed and normalized profile name (1-100 characters)."""

    value: str

    def __post_init__(self) -> None:
        cleaned = " ".join(self.value.split())
        if not cleaned or len(cleaned) > PROFILE_NAME_MAX_LENGTH:
            raise InvalidProfileName(f"Profile name must contain 1-{PROFILE_NAME_MAX_LENGTH} characters")
        object.__setattr__(self, "value", cleaned)


@dataclass(frozen=True, slots=True)
class TransportationPreference:
    """Canonical list of preferred transportation modes."""

    values: tuple[str, ...]

    def __init__(self, items: Sequence[str]) -> None:
        normalized: list[str] = []
        seen: set[str] = set()
        for raw in items:
            code = raw.strip().lower()
            if code not in SUPPORTED_TRANSPORTATION_CODES:
                raise InvalidTransportation(f"Unsupported transportation preference: {raw}")
            if code not in seen:
                seen.add(code)
                normalized.append(code)
        object.__setattr__(self, "values", tuple(normalized))


@dataclass(frozen=True, slots=True)
class AccommodationPreference:
    """Canonical list of preferred accommodation types."""

    values: tuple[str, ...]

    def __init__(self, items: Sequence[str]) -> None:
        normalized: list[str] = []
        seen: set[str] = set()
        for raw in items:
            code = raw.strip().lower()
            if code not in SUPPORTED_ACCOMMODATION_CODES:
                raise InvalidAccommodation(f"Unsupported accommodation preference: {raw}")
            if code not in seen:
                seen.add(code)
                normalized.append(code)
        object.__setattr__(self, "values", tuple(normalized))


@dataclass(frozen=True, slots=True)
class SubcategoryReference:
    """Logical reference to a Data Acquisition subcategory."""

    value: UUID
