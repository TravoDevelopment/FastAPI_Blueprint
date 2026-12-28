"""Integration tests for the /v1/source-registry endpoints against PostgreSQL."""

import runpy
from collections.abc import Awaitable, Callable
from pathlib import Path
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.main import db
from app.modules.source_registry.infrastructure.persistence.models import (
    CategoryModel,
    destination_categories,
)

BASE = "/v1/source-registry"
ClientFactory = Callable[..., Awaitable[AsyncClient]]

# The categories are seed data in the Alembic migration, but tests build the schema from the
# ORM metadata, so seed the same rows here to keep production and test data aligned.
_MIGRATION = Path(__file__).resolve().parents[2] / "migrations/versions/b4d8e1a2f9c0_add_place_registry_tables.py"
_SEED_CATEGORIES: tuple[tuple[str, str, str], ...] = runpy.run_path(str(_MIGRATION))["_SEED_CATEGORIES"]


async def test_place_registry_requires_admin(client: ClientFactory) -> None:
    http = await client(user_id=uuid4(), role="user")
    response = await http.post(
        f"{BASE}/destinations",
        json={
            "name": "Ella Rock",
            "gnIdentifier": "GN-123",
            "latitude": 6.85,
            "longitude": 81.05,
            "categoryIds": [],
        },
    )
    assert response.status_code == 403
    assert response.json()["code"] == "access_denied"


async def test_register_ella_rock_link_facility_and_approve(client: ClientFactory) -> None:
    async with db._session_factory() as session:
        session.add_all(
            CategoryModel(code=code, name=name, type=category_type, is_active=True)
            for code, name, category_type in _SEED_CATEGORIES
        )
        await session.commit()

    async with db._session_factory() as session:
        dest_cats = list(
            await session.scalars(select(CategoryModel.id).where(CategoryModel.type == "destination").limit(2))
        )
        fac_cat = await session.scalar(select(CategoryModel.id).where(CategoryModel.type == "facility").limit(1))

    assert len(dest_cats) == 2
    assert fac_cat is not None

    http = await client(user_id=uuid4(), role="admin")
    dest_resp = await http.post(
        f"{BASE}/destinations",
        json={
            "name": "Ella Rock",
            "gnIdentifier": "GN-123",
            "latitude": 6.85,
            "longitude": 81.05,
            "categoryIds": [str(cid) for cid in dest_cats],
            "description": "Hiking",
        },
    )
    assert dest_resp.status_code == 201, dest_resp.text
    dest_id = dest_resp.json()["id"]
    assert dest_resp.json()["status"] == "pending"
    assert dest_resp.headers["Location"] == f"{BASE}/destinations/{dest_id}"

    async with db._session_factory() as session:
        linked_cats = list(
            await session.scalars(
                select(destination_categories.c.category_id).where(destination_categories.c.destination_id == dest_id)
            )
        )
    assert set(linked_cats) == set(dest_cats)

    fac_resp = await http.post(
        f"{BASE}/facilities",
        json={
            "name": "Trailhead Parking",
            "latitude": 6.851,
            "longitude": 81.051,
            "categoryIds": [str(fac_cat)],
            "details": {"capacity": "25"},
        },
    )
    assert fac_resp.status_code == 201, fac_resp.text
    fac_id = fac_resp.json()["id"]

    link_resp = await http.post(
        f"{BASE}/destinations/{dest_id}/facilities",
        json={"facilityId": fac_id, "distanceMeters": 140.0, "distanceType": "haversine"},
    )
    assert link_resp.status_code == 201, link_resp.text

    ref_resp = await http.post(
        f"{BASE}/source-references",
        json={"url": "https://example.com/ella-rock", "destinationId": dest_id},
    )
    assert ref_resp.status_code == 201, ref_resp.text

    approved_dest = await http.post(f"{BASE}/destinations/{dest_id}:approve")
    assert approved_dest.status_code == 200, approved_dest.text
    assert approved_dest.json()["status"] == "approved"

    approved_fac = await http.post(f"{BASE}/facilities/{fac_id}:approve")
    assert approved_fac.status_code == 200, approved_fac.text
    assert approved_fac.json()["status"] == "approved"

    assert (await http.get(f"{BASE}/destinations")).status_code == 200
    assert (await http.get(f"{BASE}/destinations/{dest_id}")).status_code == 200
    assert (await http.get(f"{BASE}/facilities")).status_code == 200
    assert (await http.get(f"{BASE}/facilities/{fac_id}")).status_code == 200
    cats_resp = await http.get(f"{BASE}/categories")
    assert cats_resp.status_code == 200
    assert len(cats_resp.json()["categories"]) == 27
    linked_resp = await http.get(f"{BASE}/destinations/{dest_id}/facilities")
    assert linked_resp.status_code == 200
    assert len(linked_resp.json()["facilities"]) == 1
    refs_resp = await http.get(f"{BASE}/source-references", params={"destinationId": dest_id})
    assert refs_resp.status_code == 200
    assert len(refs_resp.json()["sourceReferences"]) == 1


async def test_category_hierarchy_endpoints_and_constraints(
    client: ClientFactory,
    db_session: AsyncSession,
) -> None:
    user_http = await client(user_id=uuid4(), role="user")
    forbidden_resp = await user_http.post(
        f"{BASE}/categories",
        json={"code": "FORBIDDEN_CAT", "name": "Forbidden", "type": "destination"},
    )
    assert forbidden_resp.status_code == 403

    http = await client(user_id=uuid4(), role="admin")

    # Seeded categories have parentCategoryId = None
    seeded_resp = await http.get(f"{BASE}/categories")
    assert seeded_resp.status_code == 200
    assert all(cat["parentCategoryId"] is None for cat in seeded_resp.json()["categories"])

    # Create root category
    root_resp = await http.post(
        f"{BASE}/categories",
        json={"code": "ADVENTURE_ROOT", "name": "Adventure Root", "type": "destination"},
    )
    assert root_resp.status_code == 201, root_resp.text
    root_data = root_resp.json()
    assert root_data["parentCategoryId"] is None
    assert root_resp.headers["Location"] == f"{BASE}/categories/{root_data['id']}"

    # Create subcategory
    child_resp = await http.post(
        f"{BASE}/categories",
        json={
            "code": "ROCK_CLIMBING_SUB",
            "name": "Rock Climbing Sub",
            "type": "destination",
            "parentCategoryId": root_data["id"],
        },
    )
    assert child_resp.status_code == 201, child_resp.text
    child_data = child_resp.json()
    assert child_data["parentCategoryId"] == root_data["id"]

    # Get by ID
    get_resp = await http.get(f"{BASE}/categories/{child_data['id']}")
    assert get_resp.status_code == 200
    assert get_resp.json()["parentCategoryId"] == root_data["id"]

    # List categories returns nested children under their parent
    nested_resp = await http.get(f"{BASE}/categories")
    assert nested_resp.status_code == 200
    nested_by_id = {c["id"]: c for c in nested_resp.json()["categories"]}
    assert root_data["id"] in nested_by_id
    assert child_data["id"] not in nested_by_id
    assert [c["id"] for c in nested_by_id[root_data["id"]]["children"]] == [child_data["id"]]

    # List roots only excludes child
    roots_resp = await http.get(f"{BASE}/categories", params={"rootsOnly": "true"})
    assert roots_resp.status_code == 200
    root_ids = {c["id"] for c in roots_resp.json()["categories"]}
    assert root_data["id"] in root_ids
    assert child_data["id"] not in root_ids

    # List direct children
    children_resp = await http.get(f"{BASE}/categories/{root_data['id']}/children")
    assert children_resp.status_code == 200
    assert [c["id"] for c in children_resp.json()["categories"]] == [child_data["id"]]

    # Reject non-existent parent (404)
    missing_parent_resp = await http.post(
        f"{BASE}/categories",
        json={
            "code": "MISSING_PARENT_CAT",
            "name": "Missing Parent",
            "type": "destination",
            "parentCategoryId": str(uuid4()),
        },
    )
    assert missing_parent_resp.status_code == 404

    # Reject incompatible category type (422)
    bad_type_resp = await http.post(
        f"{BASE}/categories",
        json={
            "code": "BAD_TYPE_CAT",
            "name": "Bad Type",
            "type": "facility",
            "parentCategoryId": root_data["id"],
        },
    )
    assert bad_type_resp.status_code == 422

    # ON DELETE RESTRICT prevents deleting parent while child exists
    parent_row = CategoryModel(
        id=uuid4(),
        code="RESTRICT_PARENT",
        name="Restrict Parent",
        type="destination",
        is_active=True,
        parent_category_id=None,
    )
    child_row = CategoryModel(
        id=uuid4(),
        code="RESTRICT_CHILD",
        name="Restrict Child",
        type="destination",
        is_active=True,
        parent_category_id=parent_row.id,
    )
    db_session.add_all([parent_row, child_row])
    await db_session.flush()
    with pytest.raises(IntegrityError):
        await db_session.execute(delete(CategoryModel).where(CategoryModel.id == parent_row.id))
    await db_session.rollback()
