import json
from typing import Any

import httpx
from pydantic import SecretStr

from app.modules.discovery.application.ports import DestinationSearchProvider, FacilitySearchProvider
from app.modules.discovery.domain.exceptions import DiscoveryProviderUnavailable, InvalidCoordinates
from app.modules.discovery.domain.value_objects import (
    Coordinates,
    DestinationCandidate,
    FacilityCandidate,
    GNBoundary,
    SearchRadius,
)

_DESTINATION_SYSTEM_PROMPT = (
    "You are a geographic research assistant for Sri Lanka. "
    "Return only a JSON object with a 'candidates' array. "
    "Each item must have: name (string), latitude (number), longitude (number), "
    "category_codes (array of strings), description (string), source_urls (array of absolute http/https URLs)."
)

_FACILITY_SYSTEM_PROMPT = (
    "You are a geographic research assistant for Sri Lanka. "
    "Return only a JSON object with a 'facilities' array. "
    "Each item must have: name (string), latitude (number), longitude (number), "
    "category_codes (array of strings), details (string), source_urls (array of absolute http/https URLs)."
)


async def _query_groq_json(
    *,
    api_key: SecretStr | None,
    base_url: str,
    model: str,
    timeout_seconds: float,
    system_prompt: str,
    user_prompt: str,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """Send a structured JSON chat completion request to the Groq API."""
    secret = api_key.get_secret_value().strip() if api_key is not None else ""
    if not secret:
        raise DiscoveryProviderUnavailable("Groq API key is not configured yet")

    headers = {
        "Authorization": f"Bearer {secret}",
        "Content-Type": "application/json",
    }
    body = {
        "model": model,
        "temperature": 0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }

    try:
        async with httpx.AsyncClient(timeout=timeout_seconds, transport=transport) as client:
            response = await client.post(f"{base_url.rstrip('/')}/chat/completions", headers=headers, json=body)
            response.raise_for_status()
            payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise DiscoveryProviderUnavailable("Groq API request failed") from exc

    if not isinstance(payload, dict):
        raise DiscoveryProviderUnavailable("Groq API returned an invalid response")
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        raise DiscoveryProviderUnavailable("Groq API returned no choices")
    message = choices[0].get("message")
    if not isinstance(message, dict) or not isinstance(message.get("content"), str):
        raise DiscoveryProviderUnavailable("Groq API returned an empty message")

    try:
        parsed = json.loads(message["content"])
    except ValueError as exc:
        raise DiscoveryProviderUnavailable("Groq API returned invalid JSON content") from exc
    if not isinstance(parsed, dict):
        raise DiscoveryProviderUnavailable("Groq API JSON content must be an object")
    return parsed


def _parse_coordinates(item: dict[str, Any]) -> Coordinates | None:
    lat = item.get("latitude")
    lon = item.get("longitude")
    if not isinstance(lat, (int, float)) or isinstance(lat, bool):
        return None
    if not isinstance(lon, (int, float)) or isinstance(lon, bool):
        return None
    try:
        return Coordinates(latitude=float(lat), longitude=float(lon))
    except InvalidCoordinates:
        return None


def _parse_str_tuple(value: object) -> tuple[str, ...]:
    if not isinstance(value, list):
        return ()
    return tuple(item.strip() for item in value if isinstance(item, str) and item.strip())


class _BaseGroqProvider:
    def __init__(
        self,
        api_key: SecretStr | None = None,
        base_url: str = "https://api.groq.com/openai/v1",
        model: str = "openai/gpt-oss-120b",
        timeout_seconds: float = 30.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.transport = transport

    async def _query_json(self, *, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        return await _query_groq_json(
            api_key=self.api_key,
            base_url=self.base_url,
            model=self.model,
            timeout_seconds=self.timeout_seconds,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            transport=self.transport,
        )


class GroqDestinationSearchProvider(_BaseGroqProvider, DestinationSearchProvider):
    """Discover unverified destination candidates inside a GN boundary using the Groq API."""

    async def search(
        self,
        *,
        boundary: GNBoundary,
        category_codes: tuple[str, ...],
    ) -> list[DestinationCandidate]:
        categories = ", ".join(category_codes) if category_codes else "any tourist or notable destination"
        user_prompt = (
            f"Find notable places/destinations inside Sri Lanka GN division '{boundary.identifier}' "
            f"matching categories: {categories}.\n"
            f"Boundary GeoJSON geometry: {boundary.geojson_geometry}\n"
            f'Respond as JSON: {{"candidates": [...]}}'
        )
        data = await self._query_json(system_prompt=_DESTINATION_SYSTEM_PROMPT, user_prompt=user_prompt)

        raw_candidates = data.get("candidates")
        if not isinstance(raw_candidates, list):
            return []

        results: list[DestinationCandidate] = []
        for item in raw_candidates:
            if not isinstance(item, dict):
                continue
            name = item.get("name")
            coordinates = _parse_coordinates(item)
            if not isinstance(name, str) or not name.strip() or coordinates is None:
                continue
            description = item.get("description")
            results.append(
                DestinationCandidate(
                    name=name.strip(),
                    coordinates=coordinates,
                    category_codes=_parse_str_tuple(item.get("category_codes")),
                    description=description.strip() if isinstance(description, str) else json.dumps(description or ""),
                    source_urls=_parse_str_tuple(item.get("source_urls")),
                )
            )
        return results


class GroqFacilitySearchProvider(_BaseGroqProvider, FacilitySearchProvider):
    """Discover nearby facility candidates around coordinates using the Groq API."""

    async def search(
        self,
        *,
        center: Coordinates,
        radius: SearchRadius,
        category_codes: tuple[str, ...],
    ) -> list[FacilityCandidate]:
        categories = ", ".join(category_codes) if category_codes else "any visitor facility"
        user_prompt = (
            f"Find facilities within {radius.meters} meters of coordinates "
            f"({center.latitude}, {center.longitude}) matching categories: {categories}.\n"
            f'Respond as JSON: {{"facilities": [...]}}'
        )
        data = await self._query_json(system_prompt=_FACILITY_SYSTEM_PROMPT, user_prompt=user_prompt)

        raw_facilities = data.get("facilities")
        if not isinstance(raw_facilities, list):
            return []

        results: list[FacilityCandidate] = []
        for item in raw_facilities:
            if not isinstance(item, dict):
                continue
            name = item.get("name")
            coordinates = _parse_coordinates(item)
            if not isinstance(name, str) or not name.strip() or coordinates is None:
                continue
            details = item.get("details")
            results.append(
                FacilityCandidate(
                    name=name.strip(),
                    coordinates=coordinates,
                    category_codes=_parse_str_tuple(item.get("category_codes")),
                    details=details.strip() if isinstance(details, str) else "",
                    source_urls=_parse_str_tuple(item.get("source_urls")),
                )
            )
        return results
