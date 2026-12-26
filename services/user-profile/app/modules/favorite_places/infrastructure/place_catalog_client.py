"""HTTP client adapter for verifying destinations and facilities against Data Acquisition Service."""

from uuid import UUID

import httpx

from app.modules.favorite_places.application.ports import PlaceCatalog
from app.modules.favorite_places.domain.exceptions import PlaceCatalogUnavailable
from app.modules.favorite_places.domain.value_objects import PlaceType


class HttpPlaceCatalogClient(PlaceCatalog):
    """Verifies destination/facility references through Data Acquisition's API."""

    def __init__(
        self,
        base_url: str | None = None,
        timeout_seconds: float = 10.0,
        service_token: str | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/") if base_url else None
        self.timeout_seconds = timeout_seconds
        self.service_token = service_token
        self.transport = transport

    async def exists(self, place_type: PlaceType, place_ref: UUID) -> bool:
        if not self.base_url:
            raise PlaceCatalogUnavailable("Data Acquisition base URL is not configured")

        resource = "destinations" if place_type is PlaceType.DESTINATION else "facilities"
        headers: dict[str, str] = {}
        if self.service_token:
            headers["Authorization"] = f"Bearer {self.service_token}"

        try:
            async with httpx.AsyncClient(
                base_url=self.base_url,
                timeout=self.timeout_seconds,
                transport=self.transport,
            ) as client:
                response = await client.get(f"/v1/source-registry/{resource}/{place_ref}", headers=headers)
        except httpx.HTTPError as exc:
            raise PlaceCatalogUnavailable("Data Acquisition place catalog request failed") from exc

        if response.status_code >= 500:
            raise PlaceCatalogUnavailable(f"Data Acquisition returned {response.status_code}")
        if response.status_code == 404:
            return False
        if response.status_code != 200:
            return False

        payload = response.json()
        return bool(payload.get("status", "approved") == "approved")
