import asyncio
import json
import re
from collections.abc import Awaitable, Callable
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
    "You are a knowledge organizer for tourist locations in Sri Lanka. "
    "Search the web for real places and cite real http/https source URLs. "
    "Return ONLY a JSON object with a 'candidates' array (no markdown or commentary). "
    "Each item must have: name (string), latitude (number), longitude (number), "
    "category_codes (array of strings), description (JSON object), source_urls (array of absolute http/https URLs).\n\n"
    "For each location's 'description' JSON object, provide information in a structured, concise, "
    "embedding-friendly format. Use clear sections with short sentences, suitable for both human reading "
    "and AI processing. Keep descriptions under 400 words total, using minimal filler.\n\n"
    "Use these exact JSON keys in 'description':\n"
    "- overview: One-sentence summary of the destination's essence and primary appeal; Type of Destination "
    "(National Park, Historic City, Beach Resort, Cultural Region); Core Identity or nickname.\n"
    "- location_and_size: Country / Region / Nearest Major City or Landmark; Approximate area, length, or other relevant scale.\n"
    "- history: Key historical timeline focusing on human activity that shaped the destination; Ancient origins, "
    "formative era, and modern developments; Transition to tourism and conservation status.\n"
    "- significance: Importance locally, nationally, and globally; Cultural, spiritual, scientific, and environmental "
    "relevance; Symbolic value or representation.\n"
    "- biodiversity_natural_features: Main ecosystems present; Flagship species or natural highlights; "
    "Conservation status and key environmental challenges; Seasonal variations affecting the experience.\n"
    "- highlights_and_experiences: Top attractions, landmarks, or zones; Iconic activities or experiences defining a visit.\n"
    "- visitor_experience: Vibe and atmosphere; Physical demand or activity level; Sensory impressions and pace of visit; "
    "Typical visitor profile.\n"
    "- practical_information: How to get there and around; Fees, permits, operating hours; Amenities like food, lodging, "
    "ATMs, Wi-Fi; Guidance on whether a local guide is recommended.\n"
    "- tips_and_essentials: Actionable tips for better visits; Packing essentials beyond standard items; Cultural etiquette or rules.\n"
    "- fun_facts: Short, interesting, or unique facts about the location.\n\n"
    "Instructions:\n"
    "- Keep each point concise and one sentence when possible.\n"
    "- Avoid long paragraphs; prioritize clarity and key facts.\n"
    "- Make the content embedding-friendly without losing human readability.\n"
    "- Do not use sub-bullets for sub-items; use clear sentence structure.\n"
    "- All the description should be embedding friendly and saved as a JSON object with string values."
)

_FACILITY_SYSTEM_PROMPT = (
    "You are a geographic research assistant for Sri Lanka. "
    "Search the web for real facilities and cite real http/https source URLs. "
    "Return ONLY a JSON object with a 'facilities' array (no markdown or commentary). "
    "Each item must have: name (string), latitude (number), longitude (number), "
    "category_codes (array of strings), details (string), source_urls (array of absolute http/https URLs)."
)

_JSON_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)

# Transient provider failures (rate limits, gateway errors, transport issues) are
# retried with exponential backoff; a Retry-After header overrides the delay.
_MAX_TRANSIENT_RETRIES = 3
_BASE_BACKOFF_SECONDS = 1.0
_MAX_BACKOFF_SECONDS = 16.0


async def _with_transient_retry[T](operation: Callable[[], Awaitable[T]]) -> T:
    """Await `operation`, retrying HTTP 429/5xx and transport errors with backoff."""
    last_exc: httpx.HTTPError | None = None
    for attempt in range(_MAX_TRANSIENT_RETRIES + 1):
        try:
            return await operation()
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            if status != 429 and status < 500:
                raise
            last_exc = exc
            if attempt >= _MAX_TRANSIENT_RETRIES:
                raise
            await asyncio.sleep(_retry_delay_seconds(exc.response, attempt))
        except httpx.TransportError as exc:
            last_exc = exc
            if attempt >= _MAX_TRANSIENT_RETRIES:
                raise
            await asyncio.sleep(_backoff_seconds(attempt))
    assert last_exc is not None  # pragma: no cover - loop always returns or raises
    raise last_exc


def _backoff_seconds(attempt: int) -> float:
    delay: float = min(_BASE_BACKOFF_SECONDS * 2**attempt, _MAX_BACKOFF_SECONDS)
    return delay


def _retry_delay_seconds(response: httpx.Response, attempt: int) -> float:
    retry_after = response.headers.get("retry-after")
    if retry_after:
        try:
            return max(0.0, min(float(retry_after), _MAX_BACKOFF_SECONDS))
        except ValueError:
            pass
    return _backoff_seconds(attempt)


def _boundary_bbox_summary(geojson_geometry: str) -> str:
    """Summarize GeoJSON coordinates as a compact WGS84 bounding box to keep prompts small."""
    try:
        geom = json.loads(geojson_geometry)
    except ValueError:
        return "Sri Lanka"

    coords: list[tuple[float, float]] = []

    def _collect(node: object) -> None:
        if (
            isinstance(node, list)
            and len(node) >= 2
            and isinstance(node[0], (int, float))
            and isinstance(node[1], (int, float))
        ):
            coords.append((float(node[1]), float(node[0])))
        elif isinstance(node, list):
            for child in node:
                _collect(child)

    if isinstance(geom, dict):
        _collect(geom.get("coordinates"))
    if not coords:
        return "Sri Lanka"
    lats = [c[0] for c in coords]
    lons = [c[1] for c in coords]
    return f"lat [{min(lats):.4f}, {max(lats):.4f}], lon [{min(lons):.4f}, {max(lons):.4f}]"


def _parse_destination_description(raw: Any) -> dict[str, str]:
    """Normalize LLM destination description into a flat string-valued JSON object."""
    if isinstance(raw, str):
        stripped = raw.strip()
        if not stripped:
            return {}
        if stripped.startswith("{"):
            try:
                parsed = json.loads(stripped)
            except ValueError:
                return {"overview": stripped}
            if isinstance(parsed, dict):
                raw = parsed
            else:
                return {"overview": stripped}
        else:
            return {"overview": stripped}

    if not isinstance(raw, dict):
        return {}

    result: dict[str, str] = {}
    for key, value in raw.items():
        clean_key = str(key).strip()
        if not clean_key:
            continue
        if isinstance(value, list):
            clean_val = " ".join(str(item).strip() for item in value if str(item).strip())
        elif isinstance(value, str):
            clean_val = value.strip()
        elif value is None:
            clean_val = ""
        else:
            clean_val = str(value).strip()
        if clean_val:
            result[clean_key] = clean_val
    return result


def _extract_json_object(raw: str) -> dict[str, Any]:
    cleaned = _JSON_FENCE_RE.sub("", raw.strip()).strip()
    try:
        parsed = json.loads(cleaned)
    except ValueError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start == -1 or end <= start:
            raise
        parsed = json.loads(cleaned[start : end + 1])
    if not isinstance(parsed, dict):
        raise ValueError("JSON content must be an object")
    return parsed


async def _search_tavily(
    *,
    query: str,
    api_key: str,
    timeout_seconds: float,
    max_results: int = 5,
    transport: httpx.AsyncBaseTransport | None = None,
) -> list[dict[str, str]]:
    async def _request() -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=timeout_seconds, transport=transport) as client:
            response = await client.post(
                "https://api.tavily.com/search",
                json={"api_key": api_key, "query": query, "max_results": max_results, "search_depth": "basic"},
            )
            response.raise_for_status()
            payload = response.json()
            return payload if isinstance(payload, dict) else {}

    try:
        payload = await _with_transient_retry(_request)
    except (httpx.HTTPError, ValueError) as exc:
        raise DiscoveryProviderUnavailable("Tavily web search request failed") from exc

    raw_results = payload.get("results") if isinstance(payload, dict) else None
    if not isinstance(raw_results, list):
        return []
    results: list[dict[str, str]] = []
    for item in raw_results:
        if not isinstance(item, dict):
            continue
        url = item.get("url")
        title = item.get("title")
        snippet = item.get("content")
        if isinstance(url, str) and url.startswith(("http://", "https://")):
            results.append(
                {
                    "title": title.strip() if isinstance(title, str) else "",
                    "url": url.strip(),
                    "snippet": snippet.strip()[:300] if isinstance(snippet, str) else "",
                }
            )
    return results


async def _query_llm_json(
    *,
    api_key: SecretStr | None,
    base_url: str,
    model: str,
    timeout_seconds: float,
    system_prompt: str,
    user_prompt: str,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict[str, Any]:
    """Send a JSON chat completion request to any OpenAI-compatible LLM API."""
    secret = api_key.get_secret_value().strip() if api_key is not None else ""
    if not secret:
        raise DiscoveryProviderUnavailable("LLM API key is not configured yet")

    headers = {
        "Authorization": f"Bearer {secret}",
        "Content-Type": "application/json",
    }
    body: dict[str, Any] = {
        "model": model,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }

    async def _request() -> Any:
        async with httpx.AsyncClient(timeout=timeout_seconds, transport=transport) as client:
            response = await client.post(f"{base_url.rstrip('/')}/chat/completions", headers=headers, json=body)
            response.raise_for_status()
            return response.json()

    try:
        payload = await _with_transient_retry(_request)
    except (httpx.HTTPError, ValueError) as exc:
        raise DiscoveryProviderUnavailable("LLM API request failed") from exc

    if not isinstance(payload, dict):
        raise DiscoveryProviderUnavailable("LLM API returned an invalid response")
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        raise DiscoveryProviderUnavailable("LLM API returned no choices")
    message = choices[0].get("message")
    if not isinstance(message, dict) or not isinstance(message.get("content"), str):
        raise DiscoveryProviderUnavailable("LLM API returned an empty message")

    try:
        return _extract_json_object(message["content"])
    except ValueError as exc:
        raise DiscoveryProviderUnavailable("LLM API returned invalid JSON content") from exc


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


def _ground_urls(urls: tuple[str, ...], allowed_urls: set[str] | None) -> tuple[str, ...]:
    if allowed_urls is None:
        return urls
    return tuple(url for url in urls if url in allowed_urls)


class _BaseLLMProvider:
    def __init__(
        self,
        api_key: SecretStr | None = None,
        base_url: str = "https://api.openai.com/v1",
        model: str = "gpt-4o-mini",
        timeout_seconds: float = 30.0,
        tavily_api_key: SecretStr | None = None,
        web_search_timeout_seconds: float = 15.0,
        transport: httpx.AsyncBaseTransport | None = None,
        search_transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.tavily_api_key = tavily_api_key
        self.web_search_timeout_seconds = web_search_timeout_seconds
        self.transport = transport
        self.search_transport = search_transport

    def _require_api_key(self) -> None:
        secret = self.api_key.get_secret_value().strip() if self.api_key is not None else ""
        if not secret:
            raise DiscoveryProviderUnavailable("LLM API key is not configured yet")

    def _tavily_key(self) -> str:
        return self.tavily_api_key.get_secret_value().strip() if self.tavily_api_key is not None else ""

    async def _query_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
    ) -> dict[str, Any]:
        return await _query_llm_json(
            api_key=self.api_key,
            base_url=self.base_url,
            model=self.model,
            timeout_seconds=self.timeout_seconds,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            transport=self.transport,
        )


class LLMDestinationSearchProvider(_BaseLLMProvider, DestinationSearchProvider):
    """Discover unverified destination candidates inside a GN boundary using Web Search + OpenAI-compatible LLM API."""

    async def search(
        self,
        *,
        boundary: GNBoundary,
        category_codes: tuple[str, ...],
    ) -> list[DestinationCandidate]:
        self._require_api_key()
        area_label = (
            f"{boundary.display_name} (GN {boundary.identifier})" if boundary.display_name else boundary.identifier
        )
        readable_categories = (
            ", ".join(code.replace("_", " ").lower() for code in category_codes)
            if category_codes
            else "tourist attractions and landmarks"
        )

        tavily_key = self._tavily_key()
        allowed_urls: set[str] | None = None
        web_section = ""
        if tavily_key:
            web_results = await _search_tavily(
                query=f"{area_label} Sri Lanka {readable_categories}",
                api_key=tavily_key,
                timeout_seconds=self.web_search_timeout_seconds,
                transport=self.search_transport,
            )
            if not web_results:
                return []
            allowed_urls = {item["url"] for item in web_results}
            web_section = f"Web search results (cite ONLY these URLs in source_urls): {json.dumps(web_results)}\n"

        bbox = _boundary_bbox_summary(boundary.geojson_geometry)
        user_prompt = (
            f"Find notable places/destinations inside Sri Lanka GN division '{area_label}' "
            f"matching categories: {readable_categories} (category_codes: {list(category_codes)}).\n"
            f"Approximate bounding box: {bbox}\n"
            f"{web_section}"
            f'Respond as JSON: {{"candidates": [...]}}'
        )
        data = await self._query_json(
            system_prompt=_DESTINATION_SYSTEM_PROMPT,
            user_prompt=user_prompt,
        )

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
            description = _parse_destination_description(item.get("description"))
            results.append(
                DestinationCandidate(
                    name=name.strip(),
                    coordinates=coordinates,
                    category_codes=_parse_str_tuple(item.get("category_codes")),
                    description=description,
                    source_urls=_ground_urls(_parse_str_tuple(item.get("source_urls")), allowed_urls),
                )
            )
        return results


class LLMFacilitySearchProvider(_BaseLLMProvider, FacilitySearchProvider):
    """Discover nearby facility candidates around coordinates using Web Search + OpenAI-compatible LLM API."""

    async def search(
        self,
        *,
        place_name: str | None,
        center: Coordinates,
        radius: SearchRadius,
        categories: tuple[str, ...],
    ) -> list[FacilityCandidate]:
        self._require_api_key()
        readable_categories = (
            ", ".join(category.strip() for category in categories if category.strip())
            if categories
            else "parking, accommodation, and visitor facilities"
        )

        destination_name = place_name.strip() if place_name and place_name.strip() else "the specified location"

        tavily_key = self._tavily_key()
        allowed_urls: set[str] | None = None
        web_section = ""
        if tavily_key:
            web_results = await _search_tavily(
                query=(
                    f"{destination_name}, Sri Lanka "
                    f"near coordinates {center.latitude:.4f},"
                    f"{center.longitude:.4f} "
                    f"facilities: {readable_categories}"
                ),
                api_key=tavily_key,
                timeout_seconds=self.web_search_timeout_seconds,
                transport=self.search_transport,
            )
            if not web_results:
                return []
            allowed_urls = {item["url"] for item in web_results}
            web_section = f"Web search results (cite ONLY these URLs in source_urls): {json.dumps(web_results)}\n"

        user_prompt = (
            "Find real facilities around the following tourist destination in Sri Lanka.\n"
            f"Destination name: {destination_name}\n"
            f"Destination coordinates: ({center.latitude}, {center.longitude})\n"
            f"Maximum search radius: {radius.meters} meters\n"
            f"Required facility categories: {json.dumps(list(categories))}\n\n"
            "Instructions:\n"
            "- Find real and existing facilities near the destination.\n"
            "- Match facilities to the requested human-readable categories.\n"
            "- Do not invent facilities, names, or coordinates.\n"
            "- Include only facilities within the specified search radius.\n"
            "- Provide accurate GPS coordinates.\n"
            "- Include reliable HTTP/HTTPS source URLs.\n"
            "- Do not return tourist destinations as facilities.\n"
            "- Return an empty facilities array if no reliable results are found.\n\n"
            f"{web_section}"
            'Return ONLY JSON in this format: {"facilities": [...]}'
        )
        data = await self._query_json(
            system_prompt=_FACILITY_SYSTEM_PROMPT,
            user_prompt=user_prompt,
        )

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
                    source_urls=_ground_urls(_parse_str_tuple(item.get("source_urls")), allowed_urls),
                )
            )
        return results
