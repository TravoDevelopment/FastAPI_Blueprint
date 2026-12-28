"""Public API of the user_profile module."""

from app.modules.user_profile.application.use_cases import (
    CreateUserPreferencesCommand,
    CreateUserProfileCommand,
    PersonalizationReadModel,
    PreferencesWithFeatures,
    UpdateUserPreferencesCommand,
    UpdateUserProfileCommand,
    UserProfileUseCases,
)
from app.modules.user_profile.domain.entities import PreferredFeature, UserPreferences, UserProfile
from app.modules.user_profile.domain.exceptions import ProfileNotFound

__all__ = [
    "CreateUserPreferencesCommand",
    "CreateUserProfileCommand",
    "PersonalizationReadModel",
    "PreferencesWithFeatures",
    "PreferredFeature",
    "ProfileNotFound",
    "UpdateUserPreferencesCommand",
    "UpdateUserProfileCommand",
    "UserPreferences",
    "UserProfile",
    "UserProfileUseCases",
]
