"""Integration tests for user_profile HTTP endpoints."""

from collections.abc import Awaitable, Callable, Iterator
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient

from app.main import app
from app.modules.user_profile.application.ports import CategoryCatalog
from tests.integrations.conftest import isolated_app_transaction  # noqa: F401

BASE = "/v1/profiles"
INTERNAL_BASE = "/internal/v1/profiles"
ClientFactory = Callable[..., Awaitable[AsyncClient]]
ALL_USER_OPERATIONS = (
    "createUserProfile",
    "getMyProfile",
    "updateMyProfile",
    "deleteMyProfile",
    "getMyPreferences",
    "createMyPreferences",
    "updateMyPreferences",
    "addMyPreferredFeature",
    "replaceMyPreferredFeatures",
    "removeMyPreferredFeature",
)

ACTIVE_SUBCATEGORY_A = uuid4()
ACTIVE_SUBCATEGORY_B = uuid4()


class _StubCategoryCatalog(CategoryCatalog):
    async def is_active_subcategory(self, subcategory_ref: UUID) -> bool:
        return subcategory_ref in {ACTIVE_SUBCATEGORY_A, ACTIVE_SUBCATEGORY_B}


@pytest.fixture(autouse=True)
def _override_category_catalog() -> Iterator[None]:
    with app.state.container.user_profile.category_catalog.override(_StubCategoryCatalog()):
        yield


async def test_sign_in_is_required(client: ClientFactory) -> None:
    """Anonymous callers receive 401 on protected profile endpoints."""
    http = await client()
    assert (await http.get(f"{BASE}/me")).status_code == 401


async def test_caller_without_grant_is_refused(client: ClientFactory, deny_access: Callable[[], None]) -> None:
    """Signed-in callers without an operation grant receive 403 access_denied."""
    deny_access()
    http = await client(user_id=uuid4())
    response = await http.get(f"{BASE}/me")
    assert response.status_code == 403
    assert response.json()["code"] == "access_denied"


async def test_profile_preferences_and_features_lifecycle(
    client: ClientFactory,
    grant_access: Callable[..., None],
) -> None:
    """Full lifecycle for profile, preferences, preferred features, and internal personalization."""
    grant_access(*ALL_USER_OPERATIONS, "getUserPersonalization")
    user_id = uuid4()
    http = await client(user_id=user_id)

    created = await http.post(BASE, json={"firstName": "  Ada ", "lastName": "Lovelace"})
    assert created.status_code == 201, created.text
    assert created.headers["Location"] == f"{BASE}/me"
    assert created.json()["firstName"] == "Ada"

    duplicate = await http.post(BASE, json={"firstName": "Ada"})
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == "profile_already_exists"

    fetched = await http.get(f"{BASE}/me")
    assert fetched.status_code == 200
    assert fetched.json()["lastName"] == "Lovelace"

    updated = await http.patch(f"{BASE}/me", json={"firstName": "Grace"})
    assert updated.status_code == 200
    assert updated.json()["firstName"] == "Grace"

    prefs_created = await http.post(
        f"{BASE}/me/preferences",
        json={
            "preferredTransportation": ["train", "car"],
            "preferredAccommodation": ["hotel"],
        },
    )
    assert prefs_created.status_code == 201, prefs_created.text
    assert prefs_created.json()["preferredTransportation"] == ["train", "car"]

    prefs_updated = await http.patch(
        f"{BASE}/me/preferences",
        json={"preferredAccommodation": ["hotel", "camping"]},
    )
    assert prefs_updated.status_code == 200
    assert prefs_updated.json()["preferredAccommodation"] == ["hotel", "camping"]

    added_feature = await http.post(
        f"{BASE}/me/preferences/features",
        json={"subcategoryRef": str(ACTIVE_SUBCATEGORY_A)},
    )
    assert added_feature.status_code == 201, added_feature.text
    feature_id = added_feature.json()["id"]

    invalid_feature = await http.post(
        f"{BASE}/me/preferences/features",
        json={"subcategoryRef": str(uuid4())},
    )
    assert invalid_feature.status_code == 422
    assert invalid_feature.json()["code"] == "invalid_subcategory_reference"

    replaced = await http.put(
        f"{BASE}/me/preferences/features",
        json={"subcategoryRefs": [str(ACTIVE_SUBCATEGORY_B)]},
    )
    assert replaced.status_code == 200
    assert len(replaced.json()) == 1
    new_feature_id = replaced.json()[0]["id"]
    assert new_feature_id != feature_id

    personalization = await http.get(f"{INTERNAL_BASE}/{user_id}/personalization")
    assert personalization.status_code == 200
    assert personalization.json()["profile"]["firstName"] == "Grace"
    assert len(personalization.json()["preferences"]["preferredFeatures"]) == 1

    removed = await http.delete(f"{BASE}/me/preferences/features/{new_feature_id}")
    assert removed.status_code == 204

    deleted = await http.delete(f"{BASE}/me")
    assert deleted.status_code == 204
    assert (await http.get(f"{BASE}/me")).status_code == 404
