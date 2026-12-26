"""HTTP client adapter for validating subcategories against Data Acquisition Service."""

from uuid import UUID

import httpx

from app.modules.user_profile.application.ports import CategoryCatalog
from app.modules.user_profile.domain.exceptions import CategoryCatalogUnavailable


class HttpCategoryCatalogClient(CategoryCatalog):
    """Validates active subcategory references through Data Acquisition's API."""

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

    async def is_active_subcategory(self, subcategory_ref: UUID) -> bool:
        if not self.base_url:
            raise CategoryCatalogUnavailable("Data Acquisition base URL is not configured")

        headers: dict[str, str] = {}
        if self.service_token:
            headers["Authorization"] = f"Bearer {self.service_token}"

        try:
            async with httpx.AsyncClient(
                base_url=self.base_url,
                timeout=self.timeout_seconds,
                transport=self.transport,
            ) as client:
                response = await client.get(
                    "/v1/source-registry/categories",
                    params={"activeOnly": "true"},
                    headers=headers,
                )
        except httpx.HTTPError as exc:
            raise CategoryCatalogUnavailable("Data Acquisition category catalog request failed") from exc

        if response.status_code >= 500:
            raise CategoryCatalogUnavailable(f"Data Acquisition returned {response.status_code}")
        if response.status_code != 200:
            return False

        payload = response.json()
        categories = payload.get("categories", [])
        target = str(subcategory_ref)
        return self._contains_active_subcategory(categories, target)

    @classmethod
    def _contains_active_subcategory(cls, items: list[dict[str, object]], target: str) -> bool:
        for item in items:
            parent_id = item.get("parentCategoryId") if "parentCategoryId" in item else item.get("parentId")
            if str(item.get("id")) == target and parent_id is not None and bool(item.get("isActive", True)):
                return True
            children = item.get("children")
            if isinstance(children, list) and cls._contains_active_subcategory(children, target):
                return True
        return False
