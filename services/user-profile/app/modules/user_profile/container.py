"""Dependency injection container for the user_profile module."""

from dependency_injector import containers, providers
from platform_kit.database import Database, UnitOfWork

from app.core.config import config
from app.modules.user_profile.application.use_cases import UserProfileUseCases
from app.modules.user_profile.infrastructure.category_catalog_client import HttpCategoryCatalogClient
from app.modules.user_profile.infrastructure.logging_event_publisher import LoggingEventPublisher
from app.modules.user_profile.infrastructure.persistence.sqlalchemy_preferred_feature_repository import (
    SqlAlchemyPreferredFeatureRepository,
)
from app.modules.user_profile.infrastructure.persistence.sqlalchemy_user_preferences_repository import (
    SqlAlchemyUserPreferencesRepository,
)
from app.modules.user_profile.infrastructure.persistence.sqlalchemy_user_profile_repository import (
    SqlAlchemyUserProfileRepository,
)


class UserProfileContainer(containers.DeclarativeContainer):
    db = providers.Dependency(instance_of=Database)
    uow = providers.Dependency(instance_of=UnitOfWork)

    profile_repository = providers.Factory(
        SqlAlchemyUserProfileRepository,
        session=db.provided.scoped_session,
    )
    preferences_repository = providers.Factory(
        SqlAlchemyUserPreferencesRepository,
        session=db.provided.scoped_session,
    )
    preferred_feature_repository = providers.Factory(
        SqlAlchemyPreferredFeatureRepository,
        session=db.provided.scoped_session,
    )
    category_catalog = providers.Factory(
        HttpCategoryCatalogClient,
        base_url=config.DATA_ACQUISITION_BASE_URL,
        timeout_seconds=config.DATA_ACQUISITION_TIMEOUT_SECONDS,
        service_token=(
            config.DATA_ACQUISITION_SERVICE_TOKEN.get_secret_value() if config.DATA_ACQUISITION_SERVICE_TOKEN else None
        ),
    )
    events = providers.Factory(LoggingEventPublisher, uow=uow)

    use_cases = providers.Factory(
        UserProfileUseCases,
        profile_repository=profile_repository,
        preferences_repository=preferences_repository,
        preferred_feature_repository=preferred_feature_repository,
        category_catalog=category_catalog,
        events=events,
    )
