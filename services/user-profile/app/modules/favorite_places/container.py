"""Dependency injection container for the favorite_places module."""

from dependency_injector import containers, providers
from platform_kit.database import Database, UnitOfWork

from app.core.config import config
from app.modules.favorite_places.application.use_cases import FavoritePlaceUseCases
from app.modules.favorite_places.infrastructure.logging_event_publisher import LoggingEventPublisher
from app.modules.favorite_places.infrastructure.persistence.sqlalchemy_favorite_place_repository import (
    SqlAlchemyFavoritePlaceRepository,
)
from app.modules.favorite_places.infrastructure.place_catalog_client import HttpPlaceCatalogClient
from app.modules.favorite_places.infrastructure.profile_access_adapter import UserProfileAccessAdapter
from app.modules.user_profile.public import UserProfileUseCases


class FavoritePlacesContainer(containers.DeclarativeContainer):
    db = providers.Dependency(instance_of=Database)
    uow = providers.Dependency(instance_of=UnitOfWork)
    user_profile_use_cases = providers.Dependency(instance_of=UserProfileUseCases)

    repository = providers.Factory(
        SqlAlchemyFavoritePlaceRepository,
        session=db.provided.scoped_session,
    )
    profile_access = providers.Factory(
        UserProfileAccessAdapter,
        user_profile_use_cases=user_profile_use_cases,
    )
    place_catalog = providers.Factory(
        HttpPlaceCatalogClient,
        base_url=config.DATA_ACQUISITION_BASE_URL,
        timeout_seconds=config.DATA_ACQUISITION_TIMEOUT_SECONDS,
        service_token=(
            config.DATA_ACQUISITION_SERVICE_TOKEN.get_secret_value() if config.DATA_ACQUISITION_SERVICE_TOKEN else None
        ),
    )
    events = providers.Factory(LoggingEventPublisher, uow=uow)

    use_cases = providers.Factory(
        FavoritePlaceUseCases,
        repository=repository,
        profile_access=profile_access,
        place_catalog=place_catalog,
        events=events,
        max_favorites_per_profile=config.MAX_FAVORITE_PLACES_PER_PROFILE,
    )
