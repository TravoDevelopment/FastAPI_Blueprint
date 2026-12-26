"""HTTP Pydantic schemas for the user_profile module."""

from datetime import datetime
from uuid import UUID

from platform_kit.http.pagination import CamelModel
from pydantic import Field

from app.modules.user_profile.application.use_cases import PersonalizationReadModel, PreferencesWithFeatures
from app.modules.user_profile.domain.entities import PreferredFeature, UserPreferences, UserProfile
from app.modules.user_profile.domain.value_objects import PROFILE_NAME_MAX_LENGTH


class ProfileCreate(CamelModel):
    """Body of POST /v1/profiles."""

    first_name: str | None = Field(None, max_length=PROFILE_NAME_MAX_LENGTH)
    last_name: str | None = Field(None, max_length=PROFILE_NAME_MAX_LENGTH)


class ProfileUpdate(CamelModel):
    """Body of PATCH /v1/profiles/me."""

    first_name: str | None = Field(None, max_length=PROFILE_NAME_MAX_LENGTH)
    last_name: str | None = Field(None, max_length=PROFILE_NAME_MAX_LENGTH)


class ProfileResponse(CamelModel):
    """Serialized UserProfile response."""

    id: UUID
    identity_user_id: UUID
    first_name: str | None
    last_name: str | None
    created_at: datetime | None
    updated_at: datetime | None

    @classmethod
    def from_entity(cls, profile: UserProfile) -> "ProfileResponse":
        return cls(
            id=profile.id,
            identity_user_id=profile.identity_user_id,
            first_name=profile.first_name.value if profile.first_name is not None else None,
            last_name=profile.last_name.value if profile.last_name is not None else None,
            created_at=profile.created_at,
            updated_at=profile.updated_at,
        )


class PreferencesCreate(CamelModel):
    """Body of POST /v1/profiles/me/preferences."""

    preferred_transportation: list[str] | None = None
    preferred_accommodation: list[str] | None = None


class PreferencesUpdate(CamelModel):
    """Body of PATCH /v1/profiles/me/preferences."""

    preferred_transportation: list[str] | None = None
    preferred_accommodation: list[str] | None = None


class PreferredFeatureCreate(CamelModel):
    """Body of POST /v1/profiles/me/preferences/features."""

    subcategory_ref: UUID


class PreferredFeatureReplace(CamelModel):
    """Body of PUT /v1/profiles/me/preferences/features."""

    subcategory_refs: list[UUID]


class PreferredFeatureResponse(CamelModel):
    """Serialized PreferredFeature response."""

    id: UUID
    preferences_id: UUID
    subcategory_ref: UUID
    created_at: datetime | None

    @classmethod
    def from_entity(cls, feature: PreferredFeature) -> "PreferredFeatureResponse":
        return cls(
            id=feature.id,
            preferences_id=feature.preferences_id,
            subcategory_ref=feature.subcategory_ref.value,
            created_at=feature.created_at,
        )


class PreferencesResponse(CamelModel):
    """Serialized UserPreferences response."""

    id: UUID
    profile_id: UUID
    preferred_transportation: list[str] | None
    preferred_accommodation: list[str] | None
    preferred_features: list[PreferredFeatureResponse]
    created_at: datetime | None
    updated_at: datetime | None

    @classmethod
    def from_bundle(cls, bundle: PreferencesWithFeatures) -> "PreferencesResponse":
        return cls.from_parts(bundle.preferences, bundle.preferred_features)

    @classmethod
    def from_parts(cls, prefs: UserPreferences, features: list[PreferredFeature]) -> "PreferencesResponse":
        return cls(
            id=prefs.id,
            profile_id=prefs.profile_id,
            preferred_transportation=(
                list(prefs.preferred_transportation.values) if prefs.preferred_transportation is not None else None
            ),
            preferred_accommodation=(
                list(prefs.preferred_accommodation.values) if prefs.preferred_accommodation is not None else None
            ),
            preferred_features=[PreferredFeatureResponse.from_entity(f) for f in features],
            created_at=prefs.created_at,
            updated_at=prefs.updated_at,
        )


class PersonalizationResponse(CamelModel):
    """Internal personalization read response."""

    profile: ProfileResponse
    preferences: PreferencesResponse | None

    @classmethod
    def from_model(cls, model: PersonalizationReadModel) -> "PersonalizationResponse":
        prefs = (
            PreferencesResponse.from_parts(model.preferences, model.preferred_features)
            if model.preferences is not None
            else None
        )
        return cls(profile=ProfileResponse.from_entity(model.profile), preferences=prefs)
