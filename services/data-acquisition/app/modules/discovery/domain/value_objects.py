"""Immutable inputs and unverified discovery candidates."""

from dataclasses import dataclass
from math import isfinite

from app.modules.discovery.domain.exceptions import InvalidCoordinates, InvalidGNIdentifier, InvalidSearchRadius

DESTINATION_CATEGORY_CODES: frozenset[str] = frozenset(
    {
        "BEACH_COASTAL",
        "CAMPING",
        "CULTURAL_HERITAGE",
        "ECO_TOURISM",
        "HIKING_TREKKING",
        "HISTORICAL_MONUMENT",
        "ISLAND_MARINE",
        "LAKE_RESERVOIR",
        "MOUNTAIN_SCENIC",
        "NATURE_EXPLORATION",
        "RELIGIOUS_SITE",
        "URBAN_ATTRACTION",
        "WATERFALL",
        "WELLNESS_AYURVEDA",
        "WILDLIFE_SAFARI",
    }
)

FACILITY_CATEGORY_CODES: frozenset[str] = frozenset(
    {
        "ACCOMMODATION_FACILITIES",
        "ATM_BANKING",
        "EV_CHARGING",
        "FIRST_AID_MEDICAL",
        "FOOD_BEVERAGE_FACILITIES",
        "FUEL_STATION",
        "GUIDE_SERVICE",
        "PARKING_FACILITIES",
        "PUBLIC_RESTROOM",
        "PUBLIC_TRANSPORT",
        "SOUVENIR_RETAIL",
        "VISITOR_INFORMATION",
    }
)


@dataclass(frozen=True, slots=True)
class Coordinates:
    latitude: float
    longitude: float

    def __post_init__(self) -> None:
        if not -90 <= self.latitude <= 90 or not isfinite(self.latitude):
            raise InvalidCoordinates("Latitude must be between -90 and 90")
        if not -180 <= self.longitude <= 180 or not isfinite(self.longitude):
            raise InvalidCoordinates("Longitude must be between -180 and 180")


@dataclass(frozen=True, slots=True)
class SearchRadius:
    meters: int = 1000

    def __post_init__(self) -> None:
        if type(self.meters) is not int or not 1 <= self.meters <= 50000:
            raise InvalidSearchRadius("Radius must be an integer from 1 to 50000 meters")


@dataclass(frozen=True, slots=True)
class GNSelection:
    identifier: str

    def __post_init__(self) -> None:
        cleaned = self.identifier.strip()
        if not cleaned:
            raise InvalidGNIdentifier("GN identifier is required")
        object.__setattr__(self, "identifier", cleaned)


@dataclass(frozen=True, slots=True)
class GNBoundary:
    identifier: str
    geojson_geometry: str  # WGS84 GeoJSON Polygon or MultiPolygon
    display_name: str = ""


@dataclass(frozen=True, slots=True)
class DestinationCandidate:
    name: str
    coordinates: Coordinates
    category_codes: tuple[str, ...]
    description: dict[str, str]
    source_urls: tuple[str, ...]
    youtube_urls: tuple[str, ...] = ()
    image_urls: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class FacilityCandidate:
    name: str
    coordinates: Coordinates
    category_codes: tuple[str, ...]
    details: str
    source_urls: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class GNSuggestion:
    gn_identifier: str
    name: str
    dsd: str = ""
    district: str = ""


@dataclass(frozen=True, slots=True)
class NearbyFacility:
    facility: FacilityCandidate
    distance_meters: float
