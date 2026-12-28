"""In-memory fake ports for user_profile unit tests."""

from collections.abc import Sequence
from uuid import UUID

from app.modules.user_profile.application.ports import (
    CategoryCatalog,
    EventPublisher,
    PreferredFeatureRepository,
    UserPreferencesRepository,
    UserProfileRepository,
)
from app.modules.user_profile.domain.entities import PreferredFeature, UserPreferences, UserProfile
from app.modules.user_profile.domain.events import DomainEvent
from app.modules.user_profile.domain.exceptions import (
    PreferencesAlreadyExists,
    PreferencesNotFound,
    PreferredFeatureAlreadySelected,
    PreferredFeatureNotFound,
    ProfileAlreadyExists,
    ProfileNotFound,
)


class FakeUserProfileRepository(UserProfileRepository):
    def __init__(self) -> None:
        self.items: dict[UUID, UserProfile] = {}

    async def add(self, profile: UserProfile) -> None:
        if any(p.identity_user_id == profile.identity_user_id for p in self.items.values()):
            raise ProfileAlreadyExists(f"Profile already exists for identity user {profile.identity_user_id}")
        self.items[profile.id] = profile

    async def get(self, profile_id: UUID) -> UserProfile:
        if profile_id not in self.items:
            raise ProfileNotFound()
        return self.items[profile_id]

    async def get_by_identity_user_id(self, identity_user_id: UUID) -> UserProfile:
        for profile in self.items.values():
            if profile.identity_user_id == identity_user_id:
                return profile
        raise ProfileNotFound()

    async def exists_by_identity_user_id(self, identity_user_id: UUID) -> bool:
        return any(p.identity_user_id == identity_user_id for p in self.items.values())

    async def exists(self, profile_id: UUID) -> bool:
        return profile_id in self.items

    async def update(self, profile: UserProfile) -> None:
        if profile.id not in self.items:
            raise ProfileNotFound()
        self.items[profile.id] = profile

    async def delete(self, profile_id: UUID) -> None:
        if profile_id not in self.items:
            raise ProfileNotFound()
        del self.items[profile_id]


class FakeUserPreferencesRepository(UserPreferencesRepository):
    def __init__(self) -> None:
        self.items: dict[UUID, UserPreferences] = {}

    async def get_by_profile_id(self, profile_id: UUID) -> UserPreferences:
        for prefs in self.items.values():
            if prefs.profile_id == profile_id:
                return prefs
        raise PreferencesNotFound()

    async def exists_by_profile_id(self, profile_id: UUID) -> bool:
        return any(p.profile_id == profile_id for p in self.items.values())

    async def add(self, preferences: UserPreferences) -> None:
        if any(p.profile_id == preferences.profile_id for p in self.items.values()):
            raise PreferencesAlreadyExists(f"Preferences already exist for profile {preferences.profile_id}")
        self.items[preferences.id] = preferences

    async def update(self, preferences: UserPreferences) -> None:
        if preferences.id not in self.items:
            raise PreferencesNotFound()
        self.items[preferences.id] = preferences

    async def delete(self, preferences_id: UUID) -> None:
        if preferences_id not in self.items:
            raise PreferencesNotFound()
        del self.items[preferences_id]


class FakePreferredFeatureRepository(PreferredFeatureRepository):
    def __init__(self) -> None:
        self.items: dict[UUID, PreferredFeature] = {}

    async def add(self, feature: PreferredFeature) -> None:
        if await self.exists(feature.preferences_id, feature.subcategory_ref.value):
            raise PreferredFeatureAlreadySelected("Subcategory already selected")
        self.items[feature.id] = feature

    async def get(self, feature_id: UUID) -> PreferredFeature:
        if feature_id not in self.items:
            raise PreferredFeatureNotFound()
        return self.items[feature_id]

    async def list_by_preferences_id(self, preferences_id: UUID) -> list[PreferredFeature]:
        return [f for f in self.items.values() if f.preferences_id == preferences_id]

    async def exists(self, preferences_id: UUID, subcategory_ref: UUID) -> bool:
        return any(
            f.preferences_id == preferences_id and f.subcategory_ref.value == subcategory_ref
            for f in self.items.values()
        )

    async def delete(self, feature_id: UUID) -> None:
        if feature_id not in self.items:
            raise PreferredFeatureNotFound()
        del self.items[feature_id]

    async def delete_by_preferences_id(self, preferences_id: UUID) -> None:
        to_delete = [fid for fid, f in self.items.items() if f.preferences_id == preferences_id]
        for fid in to_delete:
            del self.items[fid]


class FakeCategoryCatalog(CategoryCatalog):
    def __init__(self, active_subcategories: set[UUID] | None = None) -> None:
        self.active_subcategories = active_subcategories if active_subcategories is not None else set()

    async def is_active_subcategory(self, subcategory_ref: UUID) -> bool:
        return subcategory_ref in self.active_subcategories


class FakeEventPublisher(EventPublisher):
    def __init__(self) -> None:
        self.published: list[DomainEvent] = []

    def publish_after_commit(self, events: Sequence[DomainEvent]) -> None:
        self.published.extend(events)
