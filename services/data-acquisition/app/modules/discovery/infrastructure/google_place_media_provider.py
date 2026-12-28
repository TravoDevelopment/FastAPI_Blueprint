import asyncio
import logging

import httpx
from pydantic import SecretStr

from app.modules.discovery.application.ports.place_media_provider import PlaceMedia, PlaceMediaProvider

logger = logging.getLogger(__name__)

_YOUTUBE_SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
_GOOGLE_CSE_URL = "https://www.googleapis.com/customsearch/v1"
_TAVILY_SEARCH_URL = "https://api.tavily.com/search"


def _secret_value(secret: SecretStr | None) -> str:
    return secret.get_secret_value().strip() if secret is not None else ""


def _build_query(place_name: str, area_hint: str | None) -> str:
    parts = [place_name.strip()]
    if area_hint and area_hint.strip():
        parts.append(area_hint.strip())
    parts.append("Sri Lanka")
    return " ".join(parts)


class GooglePlaceMediaProvider(PlaceMediaProvider):
    """Fetch YouTube video links (YouTube Data API v3) and Google images (Custom Search JSON API)."""

    def __init__(
        self,
        *,
        youtube_api_key: SecretStr | None = None,
        google_cse_api_key: SecretStr | None = None,
        google_cse_id: str | None = None,
        tavily_api_key: SecretStr | None = None,
        timeout_seconds: float = 10.0,
        max_videos: int = 3,
        max_images: int = 4,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.youtube_api_key = youtube_api_key
        self.google_cse_api_key = google_cse_api_key
        self.google_cse_id = google_cse_id.strip() if google_cse_id else ""
        self.tavily_api_key = tavily_api_key
        self.timeout_seconds = timeout_seconds
        self.max_videos = max_videos
        self.max_images = max_images
        self.transport = transport

    async def search_media(self, *, place_name: str, area_hint: str | None = None) -> PlaceMedia:
        query = _build_query(place_name, area_hint)
        yt_task = self._search_youtube(query)
        img_task = self._search_images(query)
        youtube_urls, image_urls = await asyncio.gather(yt_task, img_task)
        return PlaceMedia(youtube_urls=youtube_urls, image_urls=image_urls)

    async def _search_youtube(self, query: str) -> tuple[str, ...]:
        api_key = _secret_value(self.youtube_api_key)
        if not api_key:
            return ()
        params: dict[str, str | int] = {
            "part": "snippet",
            "q": query,
            "type": "video",
            "maxResults": self.max_videos,
            "key": api_key,
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds, transport=self.transport) as client:
                response = await client.get(_YOUTUBE_SEARCH_URL, params=params)
                response.raise_for_status()
                payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("YouTube search failed for query %r: %s", query, exc)
            return ()

        items = payload.get("items") if isinstance(payload, dict) else None
        if not isinstance(items, list):
            return ()
        urls: list[str] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            item_id = item.get("id")
            video_id = item_id.get("videoId") if isinstance(item_id, dict) else None
            if isinstance(video_id, str) and video_id.strip():
                url = f"https://www.youtube.com/watch?v={video_id.strip()}"
                if url not in urls:
                    urls.append(url)
        return tuple(urls[: self.max_videos])

    async def _search_images(self, query: str) -> tuple[str, ...]:
        cse_urls = await self._search_google_cse_images(query)
        if cse_urls:
            return cse_urls
        return await self._search_tavily_images(query)

    async def _search_google_cse_images(self, query: str) -> tuple[str, ...]:
        api_key = _secret_value(self.google_cse_api_key)
        if not api_key or not self.google_cse_id:
            return ()
        params: dict[str, str | int] = {
            "q": query,
            "cx": self.google_cse_id,
            "key": api_key,
            "searchType": "image",
            "num": self.max_images,
            "safe": "active",
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds, transport=self.transport) as client:
                response = await client.get(_GOOGLE_CSE_URL, params=params)
                response.raise_for_status()
                payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("Google image search failed for query %r: %s", query, exc)
            return ()

        items = payload.get("items") if isinstance(payload, dict) else None
        if not isinstance(items, list):
            return ()
        urls: list[str] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            link = item.get("link")
            if isinstance(link, str) and link.strip().startswith(("http://", "https://")):
                clean = link.strip()
                if clean not in urls:
                    urls.append(clean)
        return tuple(urls[: self.max_images])

    async def _search_tavily_images(self, query: str) -> tuple[str, ...]:
        api_key = _secret_value(self.tavily_api_key)
        if not api_key:
            return ()
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds, transport=self.transport) as client:
                response = await client.post(
                    _TAVILY_SEARCH_URL,
                    json={
                        "api_key": api_key,
                        "query": query,
                        "max_results": self.max_images,
                        "search_depth": "basic",
                        "include_images": True,
                    },
                )
                response.raise_for_status()
                payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("Tavily image search failed for query %r: %s", query, exc)
            return ()

        images = payload.get("images") if isinstance(payload, dict) else None
        if not isinstance(images, list):
            return ()
        urls: list[str] = []
        for item in images:
            raw_url = item if isinstance(item, str) else item.get("url") if isinstance(item, dict) else None
            if isinstance(raw_url, str) and raw_url.strip().startswith(("http://", "https://")):
                clean = raw_url.strip()
                if clean not in urls:
                    urls.append(clean)
        return tuple(urls[: self.max_images])
