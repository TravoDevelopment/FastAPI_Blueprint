"""Application use cases for the user_profile module."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from app.modules.user_profile.application.ports import (
    CategoryCatalog,
    EventPublisher,
    PreferredFeatureRepository,
    UserPreferencesRepository,
    UserProfileRepository,
)
from app.modules.user_profile.domain.entities import PreferredFeature, UserPreferences, UserProfile
from app.modules.user_profile.domain.exceptions import PreferencesAlreadyExists, PreferencesNotFound
from app.modules.user_profile.domain.policies import ensure_profile_ownership, validate_preference_values
from app.modules.user_profile.domain.value_objects import ProfileName, SubcategoryReference

Clock = Callable[[], datetime]


class _UnsetType:
    pass


UNSET = _UnsetType()


def utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class CreateUserProfileCommand:
    identity_user_id: UUID
    first_name: str | None = None
    last_name: str | None = None


@dataclass(frozen=True, slots=True)
class UpdateUserProfileCommand:
    first_name: str | None | _UnsetType = UNSET
    last_name: str | None | _UnsetType = UNSET


@dataclass(frozen=True, slots=True)
class CreateUserPreferencesCommand:
    preferred_transportation: Sequence[str] | None = None
    preferred_accommodation: Sequence[str] | None = None


@dataclass(frozen=True, slots=True)
class UpdateUserPreferencesCommand:
    preferred_transportation: Sequence[str] | None | _UnsetType = UNSET
    preferred_accommodation: Sequence[str] | None | _UnsetType = UNSET


@dataclass(frozen=True, slots=True)
class PreferencesWithFeatures:
    preferences: UserPreferences
    preferred_features: list[PreferredFeature]


@dataclass(frozen=True, slots=True)
class PersonalizationReadModel:
    profile: UserProfile
    preferences: UserPreferences | None
    preferred_features: list[PreferredFeature]


class UserProfileUseCases:
    def __init__(
        self,
        profile_repository: UserProfileRepository,
        preferences_repository: UserPreferencesRepository,
        preferred_feature_repository: PreferredFeatureRepository,
        category_catalog: CategoryCatalog,
        events: EventPublisher,
        clock: Clock = utc_now,
    ) -> None:
        self.profile_repository = profile_repository
        self.preferences_repository = preferences_repository
        self.preferred_feature_repository = preferred_feature_repository
        self.category_catalog = category_catalog
        self.events = events
        self.clock = clock

    async def create_profile(self, command: CreateUserProfileCommand) -> UserProfile:
        first_name = ProfileName(command.first_name) if command.first_name is not None else None
        last_name = ProfileName(command.last_name) if command.last_name is not None else None
        already_registered = await self.profile_repository.exists_by_identity_user_id(command.identity_user_id)
        profile = UserProfile.create(
            identity_user_id=command.identity_user_id,
            first_name=first_name,
            last_name=last_name,
            already_registered=already_registered,
            at=self.clock(),
        )
        await self.profile_repository.add(profile)
        self.events.publish_after_commit(profile.pull_events())
        return profile

    async def get_profile(self, identity_user_id: UUID) -> UserProfile:
        profile = await self.profile_repository.get_by_identity_user_id(identity_user_id)
        ensure_profile_ownership(profile, identity_user_id)
        return profile

    async def get_profile_id_for_identity(self, identity_user_id: UUID) -> UUID:
        profile = await self.profile_repository.get_by_identity_user_id(identity_user_id)
        return profile.id

    async def profile_exists(self, profile_id: UUID) -> bool:
        return await self.profile_repository.exists(profile_id)

    async def update_profile(self, identity_user_id: UUID, command: UpdateUserProfileCommand) -> UserProfile:
        profile = await self.profile_repository.get_by_identity_user_id(identity_user_id)
        ensure_profile_ownership(profile, identity_user_id)
        first_name = (
            profile.first_name
            if isinstance(command.first_name, _UnsetType)
            else (ProfileName(command.first_name) if command.first_name is not None else None)
        )
        last_name = (
            profile.last_name
            if isinstance(command.last_name, _UnsetType)
            else (ProfileName(command.last_name) if command.last_name is not None else None)
        )
        changed = profile.update_details(first_name=first_name, last_name=last_name, at=self.clock())
        if changed:
            await self.profile_repository.update(profile)
            self.events.publish_after_commit(profile.pull_events())
        return profile

    async def delete_profile(self, identity_user_id: UUID) -> None:
        profile = await self.profile_repository.get_by_identity_user_id(identity_user_id)
        ensure_profile_ownership(profile, identity_user_id)
        await self.profile_repository.delete(profile.id)

    async def get_preferences(self, identity_user_id: UUID) -> PreferencesWithFeatures:
        profile = await self.profile_repository.get_by_identity_user_id(identity_user_id)
        ensure_profile_ownership(profile, identity_user_id)
        preferences = await self.preferences_repository.get_by_profile_id(profile.id)
        features = await self.preferred_feature_repository.list_by_preferences_id(preferences.id)
        return PreferencesWithFeatures(preferences=preferences, preferred_features=features)

    async def create_preferences(
        self,
        identity_user_id: UUID,
        command: CreateUserPreferencesCommand,
    ) -> PreferencesWithFeatures:
        profile = await self.profile_repository.get_by_identity_user_id(identity_user_id)
        ensure_profile_ownership(profile, identity_user_id)
        if await self.preferences_repository.exists_by_profile_id(profile.id):
            raise PreferencesAlreadyExists(f"Preferences already exist for profile {profile.id}")
        transportation, accommodation = validate_preference_values(
            preferred_transportation=list(command.preferred_transportation)
            if command.preferred_transportation is not None
            else None,
            preferred_accommodation=list(command.preferred_accommodation)
            if command.preferred_accommodation is not None
            else None,
        )
        preferences = UserPreferences.create(
            profile_id=profile.id,
            preferred_transportation=transportation,
            preferred_accommodation=accommodation,
            at=self.clock(),
        )
        await self.preferences_repository.add(preferences)
        self.events.publish_after_commit(preferences.pull_events())
        return PreferencesWithFeatures(preferences=preferences, preferred_features=[])

    async def update_preferences(
        self,
        identity_user_id: UUID,
        command: UpdateUserPreferencesCommand,
    ) -> PreferencesWithFeatures:
        profile = await self.profile_repository.get_by_identity_user_id(identity_user_id)
        ensure_profile_ownership(profile, identity_user_id)
        preferences = await self.preferences_repository.get_by_profile_id(profile.id)

        raw_transport = (
            list(preferences.preferred_transportation.values)
            if isinstance(command.preferred_transportation, _UnsetType) and preferences.preferred_transportation
            else (
                None
                if isinstance(command.preferred_transportation, _UnsetType)
                else (list(command.preferred_transportation) if command.preferred_transportation is not None else None)
            )
        )
        raw_accommodation = (
            list(preferences.preferred_accommodation.values)
            if isinstance(command.preferred_accommodation, _UnsetType) and preferences.preferred_accommodation
            else (
                None
                if isinstance(command.preferred_accommodation, _UnsetType)
                else (list(command.preferred_accommodation) if command.preferred_accommodation is not None else None)
            )
        )

        transportation, accommodation = validate_preference_values(
            preferred_transportation=raw_transport,
            preferred_accommodation=raw_accommodation,
        )
        changed = preferences.update(
            preferred_transportation=transportation,
            preferred_accommodation=accommodation,
            at=self.clock(),
        )
        if changed:
            await self.preferences_repository.update(preferences)
            self.events.publish_after_commit(preferences.pull_events())
        features = await self.preferred_feature_repository.list_by_preferences_id(preferences.id)
        return PreferencesWithFeatures(preferences=preferences, preferred_features=features)

    async def add_preferred_feature(self, identity_user_id: UUID, subcategory_ref: UUID) -> PreferredFeature:
        profile = await self.profile_repository.get_by_identity_user_id(identity_user_id)
        ensure_profile_ownership(profile, identity_user_id)
        preferences = await self.preferences_repository.get_by_profile_id(profile.id)
        ref = SubcategoryReference(subcategory_ref)
        is_valid = await self.category_catalog.is_active_subcategory(ref.value)
        already_selected = await self.preferred_feature_repository.exists(preferences.id, ref.value)
        feature = PreferredFeature.select(
            preferences_id=preferences.id,
            subcategory_ref=ref,
            is_valid_subcategory=is_valid,
            already_selected=already_selected,
            at=self.clock(),
        )
        await self.preferred_feature_repository.add(feature)
        self.events.publish_after_commit(feature.pull_events())
        return feature

    async def replace_preferred_features(
        self,
        identity_user_id: UUID,
        subcategory_refs: Sequence[UUID],
    ) -> list[PreferredFeature]:
        profile = await self.profile_repository.get_by_identity_user_id(identity_user_id)
        ensure_profile_ownership(profile, identity_user_id)
        preferences = await self.preferences_repository.get_by_profile_id(profile.id)

        unique_refs: list[SubcategoryReference] = []
        seen: set[UUID] = set()
        for raw_ref in subcategory_refs:
            if raw_ref not in seen:
                seen.add(raw_ref)
                unique_refs.append(SubcategoryReference(raw_ref))

        new_features: list[PreferredFeature] = []
        now = self.clock()
        for ref in unique_refs:
            is_valid = await self.category_catalog.is_active_subcategory(ref.value)
            feature = PreferredFeature.select(
                preferences_id=preferences.id,
                subcategory_ref=ref,
                is_valid_subcategory=is_valid,
                already_selected=False,
                at=now,
            )
            new_features.append(feature)

        await self.preferred_feature_repository.delete_by_preferences_id(preferences.id)
        all_events = []
        for feature in new_features:
            await self.preferred_feature_repository.add(feature)
            all_events.extend(feature.pull_events())
        self.events.publish_after_commit(all_events)
        return new_features

    async def remove_preferred_feature(self, identity_user_id: UUID, feature_id: UUID) -> None:
        profile = await self.profile_repository.get_by_identity_user_id(identity_user_id)
        ensure_profile_ownership(profile, identity_user_id)
        preferences = await self.preferences_repository.get_by_profile_id(profile.id)
        feature = await self.preferred_feature_repository.get(feature_id)
        feature.remove(preferences_id=preferences.id, at=self.clock())
        await self.preferred_feature_repository.delete(feature.id)
        self.events.publish_after_commit(feature.pull_events())

    async def get_personalization(self, identity_user_id: UUID) -> PersonalizationReadModel:
        profile = await self.profile_repository.get_by_identity_user_id(identity_user_id)
        try:
            preferences = await self.preferences_repository.get_by_profile_id(profile.id)
            features = await self.preferred_feature_repository.list_by_preferences_id(preferences.id)
        except PreferencesNotFound:
            preferences = None
            features = []
        return PersonalizationReadModel(profile=profile, preferences=preferences, preferred_features=features)
