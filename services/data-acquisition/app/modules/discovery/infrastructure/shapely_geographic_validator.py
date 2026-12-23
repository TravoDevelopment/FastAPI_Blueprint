from math import asin, cos, radians, sin, sqrt

from shapely import from_geojson
from shapely.errors import GEOSException
from shapely.geometry import MultiPolygon, Point, Polygon

from app.modules.discovery.application.ports import GeographicValidator
from app.modules.discovery.domain.exceptions import DiscoveryProviderUnavailable
from app.modules.discovery.domain.value_objects import Coordinates, GNBoundary

EARTH_RADIUS_METERS = 6_371_008.8


class ShapelyGeographicValidator(GeographicValidator):
    def contains(self, boundary: GNBoundary, coordinates: Coordinates) -> bool:
        try:
            polygon = from_geojson(boundary.geojson_geometry)
        except GEOSException as exc:
            raise DiscoveryProviderUnavailable("GN provider returned invalid GeoJSON geometry") from exc
        if not isinstance(polygon, (Polygon, MultiPolygon)) or polygon.is_empty or not polygon.is_valid:
            raise DiscoveryProviderUnavailable("GN provider returned an invalid boundary polygon")
        return bool(polygon.covers(Point(coordinates.longitude, coordinates.latitude)))

    def distance_meters(self, start: Coordinates, end: Coordinates) -> float:
        lat1, lon1 = radians(start.latitude), radians(start.longitude)
        lat2, lon2 = radians(end.latitude), radians(end.longitude)
        dlat, dlon = lat2 - lat1, lon2 - lon1
        haversine = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
        return 2 * EARTH_RADIUS_METERS * asin(min(1.0, sqrt(haversine)))
