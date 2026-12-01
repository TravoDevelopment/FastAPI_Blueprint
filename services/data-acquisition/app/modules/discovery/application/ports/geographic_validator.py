from abc import ABC, abstractmethod

from app.modules.discovery.domain.value_objects import Coordinates, GNBoundary


class GeographicValidator(ABC):
    @abstractmethod
    def contains(self, boundary: GNBoundary, coordinates: Coordinates) -> bool:
        """Return true for points inside or on the GN boundary."""

    @abstractmethod
    def distance_meters(self, start: Coordinates, end: Coordinates) -> float:
        """Return the geographic straight-line distance in meters."""
