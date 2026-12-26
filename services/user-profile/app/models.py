"""Model registry for Alembic and tests: import every module's ORM models here."""

from app.db import Base
from app.modules.favorite_places.infrastructure.persistence.models import FavoritePlaceModel  # noqa: F401
from app.modules.user_profile.infrastructure.persistence.models import (  # noqa: F401
    PreferredFeatureModel,
    UserPreferencesModel,
    UserProfileModel,
)

__all__ = ["Base"]
