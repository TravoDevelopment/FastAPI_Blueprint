"""Domain events for the user_profile module."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class DomainEvent:
    occurred_at: datetime

    @property
    def name(self) -> str:
        return type(self).__name__


@dataclass(frozen=True, slots=True)
class UserProfileCreated(DomainEvent):
    profile_id: UUID
    identity_user_id: UUID


@dataclass(frozen=True, slots=True)
class UserProfileUpdated(DomainEvent):
    profile_id: UUID


@dataclass(frozen=True, slots=True)
class UserPreferencesCreated(DomainEvent):
    preferences_id: UUID
    profile_id: UUID


@dataclass(frozen=True, slots=True)
class UserPreferencesUpdated(DomainEvent):
    preferences_id: UUID
    profile_id: UUID


@dataclass(frozen=True, slots=True)
class PreferredFeatureSelected(DomainEvent):
    feature_id: UUID
    preferences_id: UUID
    subcategory_ref: UUID


@dataclass(frozen=True, slots=True)
class PreferredFeatureRemoved(DomainEvent):
    feature_id: UUID
    preferences_id: UUID
    subcategory_ref: UUID
