"""Exercise the scraping schedule-occurrence endpoint through the HTTP application."""

from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from httpx import AsyncClient

ClientFactory = Callable[..., Awaitable[AsyncClient]]
SCHEDULES = "/v1/scraping-schedules/"


async def test_create_schedule_occurrence_uses_nested_schedule_path(client: ClientFactory) -> None:
    """Create an occurrence under its schedule and serialize the domain entity as the API response."""
    http = await client(user_id=uuid4())
    created_schedule = await http.post(
        SCHEDULES,
        json={
            "name": "Occurrence API test",
            "nextRunAt": (datetime.now(UTC) - timedelta(minutes=1)).isoformat(),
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
