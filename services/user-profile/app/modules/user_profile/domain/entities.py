"""Domain entities for the user_profile module."""

from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID, uuid4

from app.modules.user_profile.domain.events import (
    DomainEvent,
    PreferredFeatureRemoved,
    PreferredFeatureSelected,
    UserPreferencesCreated,
    UserPreferencesUpdated,
    UserProfileCreated,
    UserProfileUpdated,
)
from app.modules.user_profile.domain.policies import (
    check_for_same,
    ensure_feature_belongs_to_preferences,
    ensure_feature_is_not_duplicated,
    ensure_identity_user_is_not_registered,
    ensure_subcategory_is_valid,
)
from app.modules.user_profile.domain.value_objects import (
    AccommodationPreference,
    ProfileName,
    SubcategoryReference,
    TransportationPreference,
)


@dataclass(slots=True)
class UserProfile:
    """Aggregate root representing a user's basic profile."""

    id: UUID
    identity_user_id: UUID
    first_name: ProfileName | None = None
    last_name: ProfileName | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    _events: list[DomainEvent] = field(default_factory=list, repr=False, compare=False)

    @classmethod
    def create(
        cls,
        *,
        identity_user_id: UUID,
        first_name: ProfileName | None,
        last_name: ProfileName | None,
        already_registered: bool,
        at: datetime,
    ) -> "UserProfile":
        ensure_identity_user_is_not_registered(identity_user_id, exists=already_registered)
        profile = cls(
            id=uuid4(),
            identity_user_id=identity_user_id,
            first_name=first_name,
            last_name=last_name,
            created_at=at,
            updated_at=at,
        )
        profile._events.append(
            UserProfileCreated(profile_id=profile.id, identity_user_id=identity_user_id, occurred_at=at)
        )
        return profile

    def update_details(
        self,
        *,
        first_name: ProfileName | None,
        last_name: ProfileName | None,
        at: datetime,
    ) -> bool:
        if check_for_same(self, first_name=first_name, last_name=last_name):
            return False
        self.first_name = first_name
        self.last_name = last_name
        self.updated_at = at
        self._events.append(UserProfileUpdated(profile_id=self.id, occurred_at=at))
        return True

    def pull_events(self) -> list[DomainEvent]:
        events, self._events = self._events, []
        return events


@dataclass(slots=True)
class UserPreferences:
    """Travel personalization preferences owned by a UserProfile."""

    id: UUID
    profile_id: UUID
    preferred_transportation: TransportationPreference | None = None
    preferred_accommodation: AccommodationPreference | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    _events: list[DomainEvent] = field(default_factory=list, repr=False, compare=False)

    @classmethod
    def create(
        cls,
        *,
        profile_id: UUID,
        preferred_transportation: TransportationPreference | None,
        preferred_accommodation: AccommodationPreference | None,
        at: datetime,
    ) -> "UserPreferences":
        prefs = cls(
            id=uuid4(),
            profile_id=profile_id,
            preferred_transportation=preferred_transportation,
            preferred_accommodation=preferred_accommodation,
            created_at=at,
            updated_at=at,
        )
        prefs._events.append(UserPreferencesCreated(preferences_id=prefs.id, profile_id=profile_id, occurred_at=at))
        return prefs

    def update(
        self,
        *,
        preferred_transportation: TransportationPreference | None,
        preferred_accommodation: AccommodationPreference | None,
        at: datetime,
    ) -> bool:
        if check_for_same(
            self,
            preferred_transportation=preferred_transportation,
            preferred_accommodation=preferred_accommodation,
        ):
            return False
        self.preferred_transportation = preferred_transportation
        self.preferred_accommodation = preferred_accommodation
        self.updated_at = at
        self._events.append(UserPreferencesUpdated(preferences_id=self.id, profile_id=self.profile_id, occurred_at=at))
        return True

    def pull_events(self) -> list[DomainEvent]:
        events, self._events = self._events, []
        return events


@dataclass(slots=True)
class PreferredFeature:
    """One selected Data Acquisition subcategory for a UserPreferences record."""

    id: UUID
    preferences_id: UUID
    subcategory_ref: SubcategoryReference
    created_at: datetime | None = None
    _events: list[DomainEvent] = field(default_factory=list, repr=False, compare=False)

    @classmethod
    def select(
        cls,
        *,
        preferences_id: UUID,
        subcategory_ref: SubcategoryReference,
        is_valid_subcategory: bool,
        already_selected: bool,
        at: datetime,
    ) -> "PreferredFeature":
        ensure_subcategory_is_valid(subcategory_ref, is_active=is_valid_subcategory)
        ensure_feature_is_not_duplicated(preferences_id, subcategory_ref, exists=already_selected)
        feature = cls(
            id=uuid4(),
            preferences_id=preferences_id,
            subcategory_ref=subcategory_ref,
            created_at=at,
        )
        feature._events.append(
            PreferredFeatureSelected(
                feature_id=feature.id,
                preferences_id=preferences_id,
                subcategory_ref=subcategory_ref.value,
                occurred_at=at,
            )
        )
        return feature

    def remove(self, *, preferences_id: UUID, at: datetime) -> None:
        ensure_feature_belongs_to_preferences(self, preferences_id)
        self._events.append(
            PreferredFeatureRemoved(
                feature_id=self.id,
                preferences_id=self.preferences_id,
                subcategory_ref=self.subcategory_ref.value,
                occurred_at=at,
            )
        )

    def pull_events(self) -> list[DomainEvent]:
        events, self._events = self._events, []
        return events
