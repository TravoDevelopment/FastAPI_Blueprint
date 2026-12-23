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
from app.modules.discovery.infrastructure.llm_search_provider import (
    LLMDestinationSearchProvider,
    LLMFacilitySearchProvider,
)
from app.modules.discovery.infrastructure.survey_gn_boundary_provider import SurveyGNBoundaryProvider

_DDG_HTML = (
    '<div class="result"><a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.org%2Ftrail">'
    'Cedar Trail</a><a class="result__snippet">Scenic hike in Sri Lanka</a></div>'
)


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


async def test_llm_destination_provider_requires_api_key() -> None:
    provider = LLMDestinationSearchProvider(api_key=None)
    boundary = GNBoundary("498A", '{"type":"Polygon","coordinates":[]}')

    with pytest.raises(DiscoveryProviderUnavailable):
        await provider.search(boundary=boundary, category_codes=("HIKING_TREKKING",))


async def test_llm_destination_provider_parses_fenced_json() -> None:
    structured_desc = {
        "overview": "Cedar Trail is a scenic hiking route in Sri Lanka.",
        "highlights_and_experiences": "Walk through shaded forest paths.",
    }
    payload = {
        "candidates": [
            {
                "name": "Cedar Trail",
                "latitude": 6.9,
                "longitude": 79.9,
                "category_codes": ["HIKING_TREKKING"],
                "description": structured_desc,
                "source_urls": ["https://example.org/trail"],
            },
            {"name": "Bad Coords", "latitude": 999, "longitude": 79.9},
        ]
    }
    captured_body: dict[str, object] = {}

    def llm_handler(request: httpx.Request) -> httpx.Response:
        captured_body.update(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": f"```json\n{json.dumps(payload)}\n```"}}]})

    provider = LLMDestinationSearchProvider(
        api_key=SecretStr("test-key"),
        base_url="https://api.openai.com/v1",
        model="gpt-4o-mini",
        transport=httpx.MockTransport(llm_handler),
    )
    boundary = GNBoundary("498A", '{"type":"Polygon","coordinates":[]}', display_name="Makumbura North, Colombo")

    result = await provider.search(boundary=boundary, category_codes=("HIKING_TREKKING",))

    assert captured_body["model"] == "gpt-4o-mini"
    assert "tools" not in captured_body
    assert result == [
        DestinationCandidate(
            name="Cedar Trail",
            coordinates=Coordinates(6.9, 79.9),
            category_codes=("HIKING_TREKKING",),
            description=structured_desc,
            source_urls=("https://example.org/trail",),
        )
    ]


async def test_llm_facility_provider_uses_tavily_when_configured_and_maps_errors() -> None:
    payload = {
        "facilities": [
            {
                "name": "Trail Parking",
                "latitude": 6.901,
                "longitude": 79.9,
                "category_codes": ["PARKING_FACILITIES"],
                "details": "Open 24h",
                "source_urls": ["https://example.org/parking"],
            }
        ]
    }
    tavily_payload = {
        "results": [{"title": "Trail Parking", "url": "https://example.org/parking", "content": "Open 24h"}]
    }
    provider = LLMFacilitySearchProvider(
        api_key=SecretStr("test-key"),
        tavily_api_key=SecretStr("tvly-test"),
        transport=httpx.MockTransport(
            lambda _req: httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(payload)}}]})
        ),
        search_transport=httpx.MockTransport(lambda _req: httpx.Response(200, json=tavily_payload)),
    )

    result = await provider.search(
        place_name=None,
        center=Coordinates(6.9, 79.9),
        radius=SearchRadius(500),
        categories=("PARKING_FACILITIES",),
    )

    assert result == [
        FacilityCandidate(
            name="Trail Parking",
            coordinates=Coordinates(6.901, 79.9),
            category_codes=("PARKING_FACILITIES",),
            details="Open 24h",
            source_urls=("https://example.org/parking",),
        )
    ]

    failing_search = LLMFacilitySearchProvider(
        api_key=SecretStr("test-key"),
        tavily_api_key=SecretStr("tvly-test"),
        search_transport=httpx.MockTransport(lambda _req: httpx.Response(503, text="unavailable")),
    )
    with pytest.raises(DiscoveryProviderUnavailable):
        await failing_search.search(
            place_name=None,
            center=Coordinates(6.9, 79.9),
            radius=SearchRadius(500),
            categories=(),
        )


def test_settings_reads_generic_llm_env_vars() -> None:
    from app.core.config import Settings

    settings = Settings(
        LLM_API_KEY=SecretStr("gemini-k"),
        LLM_BASE_URL="https://generativelanguage.googleapis.com/v1beta/openai",
        LLM_MODEL="gemini-2.5-flash",
        LLM_TIMEOUT_SECONDS=45.0,
    )
    assert settings.LLM_API_KEY is not None
    assert settings.LLM_API_KEY.get_secret_value() == "gemini-k"
    assert settings.LLM_BASE_URL == "https://generativelanguage.googleapis.com/v1beta/openai"
    assert settings.LLM_MODEL == "gemini-2.5-flash"
    assert settings.LLM_TIMEOUT_SECONDS == 45.0


async def test_google_place_media_provider_fetches_youtube_and_images() -> None:
    from app.modules.discovery.infrastructure.google_place_media_provider import GooglePlaceMediaProvider

    def handler(request: httpx.Request) -> httpx.Response:
        if "googleapis.com/youtube/v3/search" in str(request.url):
            return httpx.Response(
                200,
                json={"items": [{"id": {"videoId": "abc123"}}, {"id": {"videoId": "xyz789"}}]},
            )
        if "googleapis.com/customsearch/v1" in str(request.url):
            return httpx.Response(
                200,
                json={"items": [{"link": "https://img.example.org/1.jpg"}, {"link": "ftp://ignored.org/2.jpg"}]},
            )
        return httpx.Response(404)

    provider = GooglePlaceMediaProvider(
        youtube_api_key=SecretStr("yt-key"),
        google_cse_api_key=SecretStr("cse-key"),
        google_cse_id="cse-id",
        transport=httpx.MockTransport(handler),
    )

    media = await provider.search_media(place_name="Sigiriya", area_hint="Matale")

    assert media.youtube_urls == (
        "https://www.youtube.com/watch?v=abc123",
        "https://www.youtube.com/watch?v=xyz789",
    )
    assert media.image_urls == ("https://img.example.org/1.jpg",)


async def test_google_place_media_provider_degrades_gracefully_on_errors_or_missing_keys() -> None:
    from app.modules.discovery.infrastructure.google_place_media_provider import GooglePlaceMediaProvider

    unconfigured = GooglePlaceMediaProvider()
    empty_media = await unconfigured.search_media(place_name="Sigiriya")
    assert empty_media.youtube_urls == ()
    assert empty_media.image_urls == ()

    failing = GooglePlaceMediaProvider(
        youtube_api_key=SecretStr("yt-key"),
        google_cse_api_key=SecretStr("cse-key"),
        google_cse_id="cse-id",
        transport=httpx.MockTransport(lambda _req: httpx.Response(403, text="quotaExceeded")),
    )
    media = await failing.search_media(place_name="Sigiriya")
    assert media.youtube_urls == ()
    assert media.image_urls == ()
