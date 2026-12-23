from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PlaceMedia:
    """Optional YouTube video and image URLs discovered for a place."""

    youtube_urls: tuple[str, ...] = ()
    image_urls: tuple[str, ...] = ()


class PlaceMediaProvider(ABC):
    @abstractmethod
    async def search_media(self, *, place_name: str, area_hint: str | None = None) -> PlaceMedia: ...
