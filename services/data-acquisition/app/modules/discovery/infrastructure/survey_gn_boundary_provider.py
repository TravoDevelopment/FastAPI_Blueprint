import json
from typing import Any

import httpx

from app.modules.discovery.application.ports import GNBoundaryProvider
from app.modules.discovery.domain.exceptions import DiscoveryProviderUnavailable, GNBoundaryNotFound
from app.modules.discovery.domain.value_objects import GNBoundary, GNSelection


def _escape_sql_literal(value: str) -> str:
    return value.replace("'", "''")


def _extract_geojson_geometry(features: list[dict[str, Any]]) -> dict[str, Any]:
    geometries: list[dict[str, Any]] = []
    for feature in features:
        geometry = feature.get("geometry")
        if isinstance(geometry, dict):
            geometries.append(geometry)
    if not geometries:
        raise DiscoveryProviderUnavailable("GN boundary endpoint returned features without geometry")
    if len(geometries) == 1:
        return geometries[0]

    polygon_rings: list[Any] = []
    for geometry in geometries:
        geom_type = geometry.get("type")
        coords = geometry.get("coordinates")
        if geom_type == "Polygon" and isinstance(coords, list):
            polygon_rings.append(coords)
        elif geom_type == "MultiPolygon" and isinstance(coords, list):
            polygon_rings.extend(coords)
    if not polygon_rings:
        return geometries[0]
    return {"type": "MultiPolygon", "coordinates": polygon_rings}


class SurveyGNBoundaryProvider(GNBoundaryProvider):
    """Fetch official Sri Lanka GN boundary GeoJSON from an ArcGIS FeatureServer layer."""

    def __init__(
        self,
        boundary_url: str | None = None,
        timeout_seconds: float = 15.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.boundary_url = boundary_url.rstrip("/") if boundary_url else None
        self.timeout_seconds = timeout_seconds
        self.transport = transport

    async def get_boundary(self, selection: GNSelection) -> GNBoundary:
        if not self.boundary_url:
            raise DiscoveryProviderUnavailable("Official GN geometry endpoint is not configured yet")

        escaped = _escape_sql_literal(selection.identifier)
        where = f"GND_NO = '{escaped}' OR GND_C = '{escaped}' OR New_GND_Code = '{escaped}' OR GND_N = '{escaped}'"
        params = {
            "where": where,
            "outFields": "GND_N,GND_NO,GND_C,New_GND_Code",
            "outSR": "4326",
            "f": "geojson",
        }

        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds, transport=self.transport) as client:
                response = await client.get(f"{self.boundary_url}/query", params=params)
                response.raise_for_status()
                payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise DiscoveryProviderUnavailable("Official GN geometry endpoint request failed") from exc

        if not isinstance(payload, dict) or "error" in payload:
            raise DiscoveryProviderUnavailable("Official GN geometry endpoint returned an error")

        features = payload.get("features")
        if not isinstance(features, list):
            raise DiscoveryProviderUnavailable("Official GN geometry endpoint returned an invalid payload")
        if not features:
            raise GNBoundaryNotFound(f"GN boundary {selection.identifier!r} was not found")

        geometry = _extract_geojson_geometry([f for f in features if isinstance(f, dict)])
        return GNBoundary(identifier=selection.identifier, geojson_geometry=json.dumps(geometry))
