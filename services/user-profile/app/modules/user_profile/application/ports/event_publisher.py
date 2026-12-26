"""Event publisher port for domain events."""

from abc import ABC, abstractmethod
from collections.abc import Sequence

from app.modules.user_profile.domain.events import DomainEvent


class EventPublisher(ABC):
    @abstractmethod
    def publish_after_commit(self, events: Sequence[DomainEvent]) -> None:
        """Schedule domain events to be published after transaction commit."""
