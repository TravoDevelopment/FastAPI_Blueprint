"""Integration tests for favorite_places HTTP endpoints."""

from collections.abc import Awaitable, Callable, Iterator
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient

from app.main import app
from app.modules.favorite_places.application.ports import PlaceCatalog
from app.modules.favorite_places.domain.value_objects import PlaceType
from tests.integrations.conftest import isolated_app_transaction  # noqa: F401

PROFILES_BASE = "/v1/profiles"
FAVORITES_BASE = "/v1/profiles/me/favorites"
ClientFactory = Callable[..., Awaitable[AsyncClient]]
ALL_OPERATIONS = (
    "createUserProfile",
    "saveMyFavoritePlace",
    "listMyFavoritePlaces",
    "getMyFavoritePlace",
    "removeMyFavoritePlace",
)

KNOWN_DESTINATION = uuid4()
KNOWN_FACILITY = uuid4()


class _StubPlaceCatalog(PlaceCatalog):
    async def exists(self, place_type: PlaceType, place_ref: UUID) -> bool:
        return (place_type, place_ref) in {
            (PlaceType.DESTINATION, KNOWN_DESTINATION),
            (PlaceType.FACILITY, KNOWN_FACILITY),
        }


@pytest.fixture(autouse=True)
def _override_place_catalog() -> Iterator[None]:
    with app.state.container.favorite_places.place_catalog.override(_StubPlaceCatalog()):
        yield


async def test_favorite_places_sign_in_required(client: ClientFactory) -> None:
    """Anonymous callers receive 401 on favorite places endpoints."""
    http = await client()
    assert (await http.get(FAVORITES_BASE)).status_code == 401


async def test_favorite_places_lifecycle_and_ownership(
    client: ClientFactory,
    grant_access: Callable[..., None],
) -> None:
    """Users can save, list, get, and remove their own favorites while strangers get 403."""
    grant_access(*ALL_OPERATIONS)
    owner_id = uuid4()
    http = await client(user_id=owner_id)
    assert (await http.post(PROFILES_BASE, json={"firstName": "Ada"})).status_code == 201

    created = await http.post(
        FAVORITES_BASE,
        json={"placeType": "destination", "placeRef": str(KNOWN_DESTINATION)},
    )
    assert created.status_code == 201, created.text
    favorite_id = created.json()["id"]
    assert created.headers["Location"] == f"{FAVORITES_BASE}/{favorite_id}"

    duplicate = await http.post(
        FAVORITES_BASE,
        json={"placeType": "destination", "placeRef": str(KNOWN_DESTINATION)},
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == "favorite_place_already_exists"

    missing_place = await http.post(
        FAVORITES_BASE,
        json={"placeType": "facility", "placeRef": str(uuid4())},
    )
    assert missing_place.status_code == 404
    assert missing_place.json()["code"] == "place_reference_not_found"

    listed = await http.get(FAVORITES_BASE)
    assert listed.status_code == 200
    assert listed.json()["pageInfo"]["totalCount"] == 1

    fetched = await http.get(f"{FAVORITES_BASE}/{favorite_id}")
    assert fetched.status_code == 200

    stranger_id = uuid4()
    stranger_http = await client(user_id=stranger_id)
    assert (await stranger_http.post(PROFILES_BASE, json={"firstName": "Bob"})).status_code == 201
    forbidden = await stranger_http.get(f"{FAVORITES_BASE}/{favorite_id}")
    assert forbidden.status_code == 403
    assert forbidden.json()["code"] == "profile_ownership_violation"

    owner_http = await client(user_id=owner_id)
    removed = await owner_http.delete(f"{FAVORITES_BASE}/{favorite_id}")
    assert removed.status_code == 204
    assert (await owner_http.get(f"{FAVORITES_BASE}/{favorite_id}")).status_code == 404
