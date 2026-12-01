import json

import httpx
import pytest
from pydantic import SecretStr

from app.modules.discovery.domain.exceptions import DiscoveryProviderUnavailable, GNBoundaryNotFound
from app.modules.discovery.domain.value_objects import (
    Coordinates,
    DestinationCandidate,
    FacilityCandidate,
    GNBoundary,
    GNSelection,
    SearchRadius,
)
from app.modules.discovery.infrastructure.groq_search_provider import (
    GroqDestinationSearchProvider,
    GroqFacilitySearchProvider,
)
from app.modules.discovery.infrastructure.survey_gn_boundary_provider import SurveyGNBoundaryProvider


async def test_survey_gn_boundary_provider_requires_configured_url() -> None:
    provider = SurveyGNBoundaryProvider(boundary_url=None)

    with pytest.raises(DiscoveryProviderUnavailable):
        await provider.get_boundary(GNSelection("498A"))


async def test_survey_gn_boundary_provider_returns_geojson_boundary() -> None:
    polygon = {
        "type": "Polygon",
        "coordinates": [[[79.9, 6.8], [79.95, 6.8], [79.95, 6.85], [79.9, 6.85], [79.9, 6.8]]],
    }
    captured_params: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured_params.update(dict(request.url.params))
        return httpx.Response(
            200, json={"type": "FeatureCollection", "features": [{"type": "Feature", "geometry": polygon}]}
        )

    provider = SurveyGNBoundaryProvider(
        boundary_url="https://lis.survey.gov.lk/server/rest/services/Admin_boundaries/FeatureServer/0",
        transport=httpx.MockTransport(handler),
    )

    boundary = await provider.get_boundary(GNSelection("O'Reilly"))

    assert boundary == GNBoundary(identifier="O'Reilly", geojson_geometry=json.dumps(polygon))
    assert captured_params["f"] == "geojson"
    assert captured_params["outSR"] == "4326"
    assert "O''Reilly" in captured_params["where"]


async def test_survey_gn_boundary_provider_raises_not_found_when_empty() -> None:
    provider = SurveyGNBoundaryProvider(
        boundary_url="https://lis.survey.gov.lk/server/rest/services/Admin_boundaries/FeatureServer/0",
        transport=httpx.MockTransport(
            lambda _req: httpx.Response(200, json={"type": "FeatureCollection", "features": []})
        ),
    )

    with pytest.raises(GNBoundaryNotFound):
        await provider.get_boundary(GNSelection("UNKNOWN"))


async def test_survey_gn_boundary_provider_maps_http_error_to_unavailable() -> None:
    provider = SurveyGNBoundaryProvider(
        boundary_url="https://lis.survey.gov.lk/server/rest/services/Admin_boundaries/FeatureServer/0",
        transport=httpx.MockTransport(lambda _req: httpx.Response(502, json={"error": "bad gateway"})),
    )

    with pytest.raises(DiscoveryProviderUnavailable):
        await provider.get_boundary(GNSelection("498A"))


async def test_groq_destination_provider_requires_api_key() -> None:
    provider = GroqDestinationSearchProvider(api_key=None)
    boundary = GNBoundary("498A", '{"type":"Polygon","coordinates":[]}')

    with pytest.raises(DiscoveryProviderUnavailable):
        await provider.search(boundary=boundary, category_codes=("TRAIL",))


async def test_groq_destination_provider_parses_valid_candidates_and_skips_invalid() -> None:
    payload = {
        "candidates": [
            {
                "name": "Cedar Trail",
                "latitude": 6.9,
                "longitude": 79.9,
                "category_codes": ["TRAIL"],
                "description": "Scenic walk",
                "source_urls": ["https://example.org/trail"],
            },
            {"name": "Bad Coords", "latitude": 999, "longitude": 79.9},
        ]
    }
    captured_body: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured_body.update(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(payload)}}]})

    provider = GroqDestinationSearchProvider(
        api_key=SecretStr("test-key"),
        model="openai/gpt-oss-120b",
        transport=httpx.MockTransport(handler),
    )
    boundary = GNBoundary("498A", '{"type":"Polygon","coordinates":[]}')

    result = await provider.search(boundary=boundary, category_codes=("TRAIL",))

    assert captured_body["model"] == "openai/gpt-oss-120b"
    assert result == [
        DestinationCandidate(
            name="Cedar Trail",
            coordinates=Coordinates(6.9, 79.9),
            category_codes=("TRAIL",),
            description="Scenic walk",
            source_urls=("https://example.org/trail",),
        )
    ]


async def test_groq_facility_provider_parses_facilities_and_maps_errors() -> None:
    payload = {
        "facilities": [
            {
                "name": "Trail Parking",
                "latitude": 6.901,
                "longitude": 79.9,
                "category_codes": ["PARKING"],
                "details": "Open 24h",
                "source_urls": ["https://example.org/parking"],
            }
        ]
    }
    provider = GroqFacilitySearchProvider(
        api_key=SecretStr("test-key"),
        transport=httpx.MockTransport(
            lambda _req: httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(payload)}}]})
        ),
    )

    result = await provider.search(
        center=Coordinates(6.9, 79.9),
        radius=SearchRadius(500),
        category_codes=("PARKING",),
    )

    assert result == [
        FacilityCandidate(
            name="Trail Parking",
            coordinates=Coordinates(6.901, 79.9),
            category_codes=("PARKING",),
            details="Open 24h",
            source_urls=("https://example.org/parking",),
        )
    ]

    failing = GroqFacilitySearchProvider(
        api_key=SecretStr("test-key"),
        transport=httpx.MockTransport(lambda _req: httpx.Response(500, text="server error")),
    )
    with pytest.raises(DiscoveryProviderUnavailable):
        await failing.search(center=Coordinates(6.9, 79.9), radius=SearchRadius(500), category_codes=())
