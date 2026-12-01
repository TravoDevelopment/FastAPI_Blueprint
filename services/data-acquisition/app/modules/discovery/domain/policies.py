"""
POLICIES: every business rule of the discovery module, in one file.

A policy is a CHECK (`ensure_*`): it answers "is this allowed?" and raises a domain error if not.
Pure query/normalization helpers (`valid_source_urls`, `normalize_name`) stay normal functions.
"""

import re
from urllib.parse import urlsplit

from app.modules.discovery.domain.exceptions import (
    CandidateOutsideBoundary,
    FacilityOutsideRadius,
    InsufficientSourceEvidence,
    InvalidCategoryCode,
    InvalidSearchRadius,
)
from app.modules.discovery.domain.value_objects import SearchRadius

_INVALID_URL_CHARACTER = re.compile(r"[^A-Za-z0-9:/?#\[\]@!$&'()*+,;=._~%\-]|%(?![0-9A-Fa-f]{2})")
_HOST_LABEL = r"[A-Za-z0-9_](?:[A-Za-z0-9_\-]*[A-Za-z0-9_])?"
_HTTP_AUTHORITY = re.compile(
    rf"(?:[A-Za-z0-9._~!$&'()*+,;=:%\-]*@)?(?:\[[^\]]+\]|{_HOST_LABEL}(?:\.{_HOST_LABEL})*\.?)(?::[0-9]+)?"
)


def _is_source_url(url: str) -> bool:
    if not isinstance(url, str) or url.count("#") > 1 or _INVALID_URL_CHARACTER.search(url):
        return False
    try:
        parsed = urlsplit(url)
        return (
            parsed.scheme in {"http", "https"}
            and _HTTP_AUTHORITY.fullmatch(parsed.netloc) is not None
            and bool(parsed.hostname)
            and (parsed.port is None or parsed.port > 0)
        )
    except ValueError:
        return False


def valid_source_urls(urls: tuple[str, ...]) -> tuple[str, ...]:
    """Keep only absolute HTTP(S) URLs, in provider order."""
    return tuple(url for url in urls if _is_source_url(url))


def normalize_name(name: str) -> str:
    return " ".join(name.casefold().split())


def ensure_nonnegative_distance(distance_meters: float) -> None:
    """Distances must be non-negative."""
    if distance_meters < 0:
        raise InvalidSearchRadius("Distance cannot be negative")


def ensure_within_radius(*, distance_meters: float, radius: SearchRadius) -> None:
    """Facility distance must be within the configured search radius."""
    ensure_nonnegative_distance(distance_meters)
    if distance_meters > radius.meters:
        raise FacilityOutsideRadius(f"Facility is {distance_meters:.1f} m away; radius is {radius.meters} m")


def ensure_has_source_evidence(urls: tuple[str, ...]) -> None:
    """Candidates must include at least one valid HTTP(S) source URL."""
    if not any(_is_source_url(url) for url in urls):
        raise InsufficientSourceEvidence("Candidate has no valid HTTP(S) source evidence")


def ensure_within_boundary(*, inside: bool) -> None:
    """Destination candidates must fall within the requested GN boundary."""
    if not inside:
        raise CandidateOutsideBoundary("Candidate coordinates are outside the GN boundary")


def ensure_valid_category_codes(codes: tuple[str, ...], *, allowed: frozenset[str], kind: str) -> tuple[str, ...]:
    """Ensure every requested category code belongs to the fixed catalog."""
    normalized = tuple(dict.fromkeys(code.strip().upper() for code in codes if code.strip()))
    invalid = [code for code in normalized if code not in allowed]
    if invalid:
        raise InvalidCategoryCode(f"Unsupported {kind} category codes: {', '.join(invalid)}")
    return normalized
