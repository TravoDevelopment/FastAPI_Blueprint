import json

import pytest

from app.modules.discovery.domain.value_objects import Coordinates, GNBoundary
from app.modules.discovery.infrastructure.shapely_geographic_validator import ShapelyGeographicValidator

EXTERIOR = [[79, 6], [80, 6], [80, 7], [79, 7], [79, 6]]
HOLE = [[79.25, 6.25], [79.75, 6.25], [79.75, 6.75], [79.25, 6.75], [79.25, 6.25]]
SECOND_EXTERIOR = [[81, 6], [82, 6], [82, 7], [81, 7], [81, 6]]


@pytest.mark.parametrize(
    ("coordinates", "covered"),
    [
        pytest.param(Coordinates(6.1, 79.1), True, id="interior-lon-lat"),
        pytest.param(Coordinates(6.5, 79), True, id="boundary"),
        pytest.param(Coordinates(6.5, 79.5), False, id="hole"),
        pytest.param(Coordinates(6.5, 78.9), False, id="outside"),
        pytest.param(Coordinates(79.1, 6.1), False, id="swapped-axes"),
    ],
)
def test_polygon_coverage_includes_edges_but_excludes_holes(coordinates: Coordinates, covered: bool) -> None:
    """GeoJSON uses longitude first and includes boundary points but not hole interiors."""
    boundary = GNBoundary("GN-42", json.dumps({"type": "Polygon", "coordinates": [EXTERIOR, HOLE]}))

    assert ShapelyGeographicValidator().contains(boundary, coordinates) is covered


def test_multipolygon_covers_disconnected_components_but_not_the_gap() -> None:
    """A GN boundary may consist of more than one disconnected polygon."""
    boundary = GNBoundary("GN-42", json.dumps({"type": "MultiPolygon", "coordinates": [[EXTERIOR], [SECOND_EXTERIOR]]}))
    geography = ShapelyGeographicValidator()

    assert geography.contains(boundary, Coordinates(6.5, 79.5))
    assert geography.contains(boundary, Coordinates(6.5, 81.5))
    assert not geography.contains(boundary, Coordinates(6.5, 80.5))


def test_geographic_distance_is_symmetric_and_measured_in_meters() -> None:
    """One hundredth of a degree of latitude is roughly 1.112 km; identical points are zero meters apart."""
    geography = ShapelyGeographicValidator()
    start = Coordinates(6.5, 79.5)
    end = Coordinates(6.51, 79.5)

    assert geography.distance_meters(start, start) == 0
    assert geography.distance_meters(start, end) == pytest.approx(1_112, abs=2)
    assert geography.distance_meters(end, start) == pytest.approx(1_112, abs=2)
