"""Exercise the scraping schedule-occurrence endpoint through the HTTP application."""

from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from httpx import AsyncClient

from app.core.config import config
from app.modules.scraping_jobs.infrastructure.arq_parent_execution_queue import ArqParentExecutionQueue

ClientFactory = Callable[..., Awaitable[AsyncClient]]
SCHEDULES = "/v1/scraping-schedules/"
OCCURRENCES = "/v1/schedule-occurrences/"
PARENT_EXECUTIONS = "/v1/parent-executions/"
JOBS = "/v1/scraping-jobs/"


async def test_create_schedule_occurrence_uses_nested_schedule_path(client: ClientFactory) -> None:
    """Create an occurrence under its schedule and serialize the domain entity as the API response."""
    http = await client(user_id=uuid4())
    created_schedule = await http.post(
        SCHEDULES,
        json={
            "name": "Occurrence API test",
            "nextRunAt": (datetime.now(UTC) - timedelta(minutes=1)).isoformat(),
            "gnIdentifiers": ["GN-001"],
        },
    )
    assert created_schedule.status_code == 201, created_schedule.text
    schedule_id = created_schedule.json()["id"]

    enabled_schedule = await http.post(f"{SCHEDULES}{schedule_id}:enable")
    assert enabled_schedule.status_code == 200, enabled_schedule.text

    response = await http.post(f"{SCHEDULES}{schedule_id}/occurrences")

    assert response.status_code == 201, response.text
    assert response.json()["scheduleId"] == schedule_id
    assert response.json()["status"] == "pending"
    assert response.json()["id"]


async def _create_schedule(http: AsyncClient) -> dict[str, object]:
    created = await http.post(
        SCHEDULES,
        json={
            "name": "Read endpoints test",
            "nextRunAt": (datetime.now(UTC) + timedelta(days=1)).isoformat(),
            "gnIdentifiers": ["GN-001"],
        },
    )
    assert created.status_code == 201, created.text
    payload: dict[str, object] = created.json()
    return payload


async def test_list_and_get_scraping_schedules(client: ClientFactory) -> None:
    """Read endpoints expose the created schedule both in the collection and by id."""
    http = await client(user_id=uuid4())
    schedule = await _create_schedule(http)

    listed = await http.get(SCHEDULES)
    assert listed.status_code == 200, listed.text
    body = listed.json()
    assert schedule["id"] in {item["id"] for item in body["items"]}
    assert body["totalCount"] >= 1

    fetched = await http.get(f"{SCHEDULES}{schedule['id']}")
    assert fetched.status_code == 200, fetched.text
    assert fetched.json()["id"] == schedule["id"]


async def test_list_and_get_schedule_occurrences(client: ClientFactory) -> None:
    """Occurrences can be listed and fetched by id."""
    http = await client(user_id=uuid4())
    schedule = await _create_schedule(http)
    enabled = await http.post(f"{SCHEDULES}{schedule['id']}:enable")
    assert enabled.status_code == 200, enabled.text
    created = await http.post(f"{SCHEDULES}{schedule['id']}/occurrences")
    assert created.status_code == 201, created.text
    occurrence = created.json()

    listed = await http.get(OCCURRENCES)
    assert listed.status_code == 200, listed.text
    assert occurrence["id"] in {item["id"] for item in listed.json()["items"]}

    fetched = await http.get(f"{OCCURRENCES}{occurrence['id']}")
    assert fetched.status_code == 200, fetched.text
    assert fetched.json()["scheduleId"] == schedule["id"]
    assert fetched.json()["dueAt"] == occurrence["dueAt"]


async def test_list_and_get_parent_executions(client: ClientFactory) -> None:
    """Parent executions can be listed and fetched by id."""
    http = await client(user_id=uuid4())
    created = await http.post(
        PARENT_EXECUTIONS,
        json={"triggerType": "manual", "gnIdentifiers": ["GN-001"]},
    )
    assert created.status_code == 201, created.text
    parent = created.json()

    listed = await http.get(PARENT_EXECUTIONS)
    assert listed.status_code == 200, listed.text
    assert parent["id"] in {item["id"] for item in listed.json()["items"]}

    fetched = await http.get(f"{PARENT_EXECUTIONS}{parent['id']}")
    assert fetched.status_code == 200, fetched.text
    assert fetched.json()["id"] == parent["id"]


async def test_list_attempts_returns_not_found_for_unknown_job(client: ClientFactory) -> None:
    """Attempts for an unknown scraping job return the domain not-found problem."""
    http = await client(user_id=uuid4())

    response = await http.get(f"{JOBS}{uuid4()}/attempts")

    assert response.status_code == 404, response.text
    assert response.json()["code"] == "scraping_job_not_found"


async def test_run_now_is_admin_only_and_queues_a_parent_execution(
    client: ClientFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A regular user is refused; an admin starts a manual parent and enqueues it after commit."""
    monkeypatch.setattr(config, "REDIS_URL", "redis://localhost:6379/0")
    enqueued = AsyncMock()
    monkeypatch.setattr(ArqParentExecutionQueue, "enqueue", enqueued)

    user_http = await client(user_id=uuid4(), role="user")
    schedule = await _create_schedule(user_http)

    denied = await user_http.post(f"{SCHEDULES}{schedule['id']}:run-now")
    assert denied.status_code == 403, denied.text
    enqueued.assert_not_awaited()

    admin_http = await client(user_id=uuid4(), role="admin")
    response = await admin_http.post(f"{SCHEDULES}{schedule['id']}:run-now")

    assert response.status_code == 202, response.text
    body = response.json()
    assert body["scheduleId"] == schedule["id"]
    assert body["triggerType"] == "manual"
    assert body["status"] == "discovering"
    enqueued.assert_awaited_once()
    assert enqueued.await_args is not None
    assert str(enqueued.await_args.args[0]) == body["id"]

    fetched = await admin_http.get(f"{PARENT_EXECUTIONS}{body['id']}")
    assert fetched.status_code == 200, fetched.text
    assert fetched.json()["id"] == body["id"]


async def test_scraping_schedules_and_parent_executions_enforce_access_control(
    client: ClientFactory,
    deny_access: Callable[[], None],
) -> None:
    """Anonymous callers get 401 and ungranted authenticated callers get 403."""
    anon_http = await client()
    assert (await anon_http.get(SCHEDULES)).status_code == 401
    assert (await anon_http.get(PARENT_EXECUTIONS)).status_code == 401

    deny_access()
    user_http = await client(user_id=uuid4(), role="user")
    assert (await user_http.get(SCHEDULES)).status_code == 403
    assert (
        await user_http.post(PARENT_EXECUTIONS, json={"triggerType": "manual", "gnIdentifiers": ["GN-001"]})
    ).status_code == 403


async def test_scheduled_end_to_end_occurrence_claim_discover_and_reconcile(
    client: ClientFactory,
) -> None:
    """Create schedule -> enable -> create occurrence -> claim -> discover -> list jobs -> reconcile."""
    http = await client(user_id=uuid4())
    created_schedule = await http.post(
        SCHEDULES,
        json={
            "name": "Scheduled E2E",
            "nextRunAt": (datetime.now(UTC) - timedelta(minutes=1)).isoformat(),
            "gnIdentifiers": ["GN-E2E"],
        },
    )
    assert created_schedule.status_code == 201, created_schedule.text
    schedule_id = created_schedule.json()["id"]

    assert (await http.post(f"{SCHEDULES}{schedule_id}:enable")).status_code == 200

    occ_resp = await http.post(f"{SCHEDULES}{schedule_id}/occurrences")
    assert occ_resp.status_code == 201, occ_resp.text
    occurrence_id = occ_resp.json()["id"]

    claim_resp = await http.post(
        f"{OCCURRENCES}{occurrence_id}:claim",
        json={"scheduleId": schedule_id},
    )
    assert claim_resp.status_code == 201, claim_resp.text
    parent = claim_resp.json()
    assert parent["triggerType"] == "scheduled"
    assert parent["gnIdentifiers"] == ["GN-E2E"]
    parent_id = parent["id"]

    discover_resp = await http.post(f"{PARENT_EXECUTIONS}{parent_id}/scraping-jobs")
    assert discover_resp.status_code == 201, discover_resp.text

    jobs_resp = await http.get(f"{PARENT_EXECUTIONS}{parent_id}/scraping-jobs")
    assert jobs_resp.status_code == 200, jobs_resp.text
    assert jobs_resp.json()["pageInfo"]["totalCount"] == 0

    reconcile_resp = await http.post(f"{PARENT_EXECUTIONS}{parent_id}:reconcile")
    assert reconcile_resp.status_code == 200, reconcile_resp.text
    assert reconcile_resp.json()["status"] == "succeeded"
