"""Discovery previews through the real app, bearer-token resolver, and shipped access policy."""

from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock, Mock, create_autospec
from uuid import uuid4

import jwt
import pytest
from app.modules.discovery.infrastructure.groq_search_provider import (
    GroqDestinationSearchProvider,
    GroqFacilitySearchProvider,
)
from httpx import ASGITransport, AsyncClient

from app.core.config import config
from app.main import app, container, db
from app.modules.discovery.application.use_cases import (
    AreaDiscoveryResult,
    DestinationDiscoveryResult,
    DiscoverAreaCommand,
    DiscoverDestinationsCommand,
    DiscoverFacilitiesCommand,
    DiscoveryUseCases,
)
from app.modules.discovery.domain.value_objects import (
    Coordinates,
    DestinationCandidate,
    FacilityCandidate,
    NearbyFacility,
)
from app.modules.discovery.infrastructure.llm_search_provider import (
    LLMDestinationSearchProvider,
    LLMFacilitySearchProvider,
)
from app.modules.discovery.infrastructure.survey_gn_boundary_provider import SurveyGNBoundaryProvider

BASE = "/v1/discovery"
DESTINATION_BODY = {"gnIdentifier": "GN-42", "categoryCodes": ["HIKING_TREKKING"]}
FACILITY_BODY = {"latitude": 6.9, "longitude": 79.9, "radiusMeters": 600, "categoryCodes": ["PARKING_FACILITIES"]}
AREA_BODY = {
    "gnIdentifier": "GN-42",
    "destinationCategoryCodes": ["HIKING_TREKKING"],
    "facilityCategoryCodes": ["PARKING_FACILITIES"],
    "radiusMeters": 600,
}
REQUESTS = [("destinations", DESTINATION_BODY), ("facilities", FACILITY_BODY), ("area", AREA_BODY)]

DESTINATION = DestinationCandidate(
    "Cedar Trail",
    Coordinates(6.9, 79.9),
    ("TRAIL",),
    {"overview": "A trail through the woods"},
    ("https://example.org/trail",),
)
FACILITY = FacilityCandidate(
    "Trail Parking", Coordinates(6.901, 79.9), ("PARKING",), "Trailhead parking", ("https://example.org/parking",)
)
DESTINATION_RESULT = DestinationDiscoveryResult((DESTINATION,), rejected_count=1)
NEARBY = NearbyFacility(FACILITY, 120.5)
DESTINATION_JSON = {
    "name": "Cedar Trail",
    "coordinates": {"latitude": 6.9, "longitude": 79.9},
    "categoryCodes": ["TRAIL"],
    "description": {"overview": "A trail through the woods"},
    "sourceUrls": ["https://example.org/trail"],
    "youtubeUrls": [],
    "imageUrls": [],
    "verificationStatus": "unverified",
}

DESTINATION_RESPONSE = {"candidates": [DESTINATION_JSON], "rejectedCount": 1, "persisted": False}
NEARBY_JSON = {
    "facility": {
        "name": "Trail Parking",
        "coordinates": {"latitude": 6.901, "longitude": 79.9},
        "categoryCodes": ["PARKING"],
        "details": "Trailhead parking",
        "sourceUrls": ["https://example.org/parking"],
        "verificationStatus": "unverified",
    },
    "distanceMeters": 120.5,
}


ClientFactory = Callable[..., Awaitable[AsyncClient]]


@pytest.fixture
async def discovery_client(monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[ClientFactory]:
    """Like the service client, but runnable with --noconftest and no database connection."""
    connect = Mock(side_effect=AssertionError("Discovery previews must not connect to PostgreSQL"))
    monkeypatch.setattr(db.engine.pool, "connect", connect)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://localhost") as http:

        async def client(*, role: str | None = None) -> AsyncClient:
            if role is None:
                http.headers.pop("Authorization", None)
                return http
            now = datetime.now(UTC)
            token = jwt.encode(
                {"sub": str(uuid4()), "role": role, "type": "access", "iat": now, "exp": now + timedelta(minutes=5)},
                config.JWT_SECRET_KEY.get_secret_value(),
                algorithm=config.JWT_ALGORITHM,
            )
            http.headers["Authorization"] = f"Bearer {token}"
            return http

        yield client
    connect.assert_not_called()


@pytest.fixture
def discovery_mocks() -> Iterator[MagicMock]:
    """Stub use-case results while leaving routing, validation, and authorization intact."""
    use_cases = create_autospec(DiscoveryUseCases, instance=True, spec_set=True)
    use_cases.discover_destinations.return_value = DESTINATION_RESULT
    use_cases.discover_facilities.return_value = (NEARBY,)
    use_cases.discover_area.return_value = AreaDiscoveryResult(DESTINATION_RESULT, ((NEARBY,),))
    with container.discovery.use_cases.override(use_cases):
        yield use_cases


async def test_admin_can_preview_destinations(discovery_client: ClientFactory, discovery_mocks: MagicMock) -> None:
    """A real admin grant permits the destination preview and returns unverified camelCase candidates."""
    http = await discovery_client(role="admin")
    response = await http.post(f"{BASE}/destinations", json=DESTINATION_BODY)

    assert response.status_code == 200, response.text
    assert response.json() == DESTINATION_RESPONSE
    discovery_mocks.discover_destinations.assert_awaited_once_with(
        DiscoverDestinationsCommand("GN-42", ("HIKING_TREKKING",))
    )


async def test_admin_can_preview_facilities(discovery_client: ClientFactory, discovery_mocks: MagicMock) -> None:
    """Facility previews return source evidence and distanceMeters without persisting the candidates."""
    http = await discovery_client(role="admin")
    response = await http.post(f"{BASE}/facilities", json=FACILITY_BODY)

    assert response.status_code == 200, response.text
    assert response.json() == {"facilities": [NEARBY_JSON], "persisted": False}
    discovery_mocks.discover_facilities.assert_awaited_once_with(
        DiscoverFacilitiesCommand(Coordinates(6.9, 79.9), 600, ("PARKING_FACILITIES",))
    )


async def test_admin_can_preview_an_area(discovery_client: ClientFactory, discovery_mocks: MagicMock) -> None:
    """Area previews expose destination results and their aligned nearbyByDestination buckets in camelCase."""
    http = await discovery_client(role="admin")
    response = await http.post(f"{BASE}/area", json=AREA_BODY)

    assert response.status_code == 200, response.text
    assert response.json() == {
        "destinations": [DESTINATION_JSON],
        "nearbyByDestination": [[NEARBY_JSON]],
        "rejectedCount": 1,
        "persisted": False,
    }
    discovery_mocks.discover_area.assert_awaited_once_with(
        DiscoverAreaCommand("GN-42", ("HIKING_TREKKING",), ("PARKING_FACILITIES",), 600)
    )


@pytest.mark.parametrize(("path", "body"), REQUESTS)
async def test_discovery_requires_sign_in(discovery_client: ClientFactory, path: str, body: dict[str, object]) -> None:
    """Discovery previews are not available to unauthenticated callers."""
    http = await discovery_client()
    response = await http.post(f"{BASE}/{path}", json=body)

    assert response.status_code == 401, response.text


@pytest.mark.parametrize(("path", "body"), REQUESTS)
async def test_discovery_denies_a_regular_user(
    discovery_client: ClientFactory, discovery_mocks: MagicMock, path: str, body: dict[str, object]
) -> None:
    """The shipped policy rejects ordinary users before dispatching any discovery command."""
    http = await discovery_client(role="user")
    response = await http.post(f"{BASE}/{path}", json=body)

    assert response.status_code == 403, response.text
    assert response.json()["code"] == "access_denied"
    discovery_mocks.discover_destinations.assert_not_awaited()
    discovery_mocks.discover_facilities.assert_not_awaited()
    discovery_mocks.discover_area.assert_not_awaited()


@pytest.mark.parametrize(("path", "body"), REQUESTS)
async def test_admin_gets_503_when_providers_are_unconfigured(
    discovery_client: ClientFactory, path: str, body: dict[str, object]
) -> None:
    """The default adapters report unavailability as Problem Details rather than fabricated results."""
    http = await discovery_client(role="admin")
    with (
        container.discovery.boundary_provider.override(SurveyGNBoundaryProvider(boundary_url=None)),
        container.discovery.destination_provider.override(LLMDestinationSearchProvider(api_key=None)),
        container.discovery.facility_provider.override(LLMFacilitySearchProvider(api_key=None)),
    ):
        response = await http.post(f"{BASE}/{path}", json=body)

    assert response.status_code == 503, response.text
    assert response.headers["content-type"].split(";", 1)[0] == "application/problem+json"
    assert response.json()["status"] == 503
    assert response.json()["code"] == "discovery_provider_unavailable"
    assert "candidates" not in response.json()
