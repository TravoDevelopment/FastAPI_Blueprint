import math
from dataclasses import FrozenInstanceError

import pytest

from app.modules.discovery.domain.exceptions import (
    CandidateOutsideBoundary,
    FacilityOutsideRadius,
    InsufficientSourceEvidence,
    InvalidCoordinates,
    InvalidGNIdentifier,
    InvalidSearchRadius,
)
from app.modules.discovery.domain.policies import (
    ensure_has_source_evidence,
    ensure_nonnegative_distance,
    ensure_within_boundary,
    ensure_within_radius,
)
from app.modules.discovery.domain.value_objects import Coordinates, GNSelection, SearchRadius


@pytest.mark.parametrize(
    ("latitude", "longitude"),
    [(-91, 80), (91, 80), (6, -181), (6, 181), (math.nan, 80), (6, math.nan), (math.inf, 80), (6, -math.inf)],
)
def test_coordinates_reject_invalid_values(latitude: float, longitude: float) -> None:
    """Coordinates reject out-of-range and non-finite values on either axis."""
    with pytest.raises(InvalidCoordinates):
        Coordinates(latitude, longitude)


def test_coordinates_accept_inclusive_limits_and_are_immutable() -> None:
    """Both inclusive axis limits are valid, and coordinates cannot change after construction."""
    southwest = Coordinates(-90, -180)
    northeast = Coordinates(90, 180)
    assert (southwest.latitude, southwest.longitude) == (-90, -180)
    assert (northeast.latitude, northeast.longitude) == (90, 180)
    with pytest.raises(FrozenInstanceError):
        northeast.latitude = 0  # type: ignore[misc]


@pytest.mark.parametrize("meters", [-1, 0, 50_001])
def test_search_radius_rejects_values_outside_the_limits(meters: int) -> None:
    """Search radii must be positive and at most 50 km."""
    with pytest.raises(InvalidSearchRadius):
        SearchRadius(meters)


def test_search_radius_defaults_to_one_kilometer_and_accepts_limits() -> None:
    """The default is 1,000 meters, and both explicit limits are allowed."""
    assert SearchRadius().meters == 1_000
    assert SearchRadius(1).meters == 1
    assert SearchRadius(50_000).meters == 50_000


@pytest.mark.parametrize("identifier", ["", " \t\n"])
def test_gn_selection_rejects_blank_identifiers(identifier: str) -> None:
    """A GN identifier is required after trimming whitespace."""
    with pytest.raises(InvalidGNIdentifier):
        GNSelection(identifier)


def test_gn_selection_strips_surrounding_whitespace() -> None:
    """Trimming preserves the identifier supplied to the boundary provider."""
    assert GNSelection("  GN-42\t").identifier == "GN-42"


def test_ensure_within_radius_accepts_inclusive_limits_and_rejects_violations() -> None:
    """Distances from 0 to radius.meters pass; negative or out-of-range distances raise."""
    radius = SearchRadius(1_000)
    ensure_nonnegative_distance(0)
    ensure_within_radius(distance_meters=0, radius=radius)
    ensure_within_radius(distance_meters=1_000, radius=radius)

    with pytest.raises(InvalidSearchRadius):
        ensure_within_radius(distance_meters=-1, radius=radius)
    with pytest.raises(FacilityOutsideRadius):
        ensure_within_radius(distance_meters=1_000.1, radius=radius)


def test_ensure_has_source_evidence_requires_at_least_one_http_url() -> None:
    """At least one absolute HTTP(S) URL is required."""
    ensure_has_source_evidence(("/relative", "https://example.org/place"))

    with pytest.raises(InsufficientSourceEvidence):
        ensure_has_source_evidence(())
    with pytest.raises(InsufficientSourceEvidence):
        ensure_has_source_evidence(("/relative", "ftp://example.org/place", "https:///no-host"))


def test_ensure_within_boundary_rejects_outside_coordinates() -> None:
    """Coordinates outside the boundary raise CandidateOutsideBoundary."""
    ensure_within_boundary(inside=True)

    with pytest.raises(CandidateOutsideBoundary):
        ensure_within_boundary(inside=False)
