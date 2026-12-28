from dependency_injector import containers, providers
from platform_kit.database import Database, UnitOfWork

from app.core.config import config
from app.modules.favorite_places.container import FavoritePlacesContainer
from app.modules.user_profile.container import UserProfileContainer


class Container(containers.DeclarativeContainer):
    """Composition root: shared infrastructure plus one sub-container per module."""

    wiring_config = containers.WiringConfiguration(packages=["app.modules"])

    db = providers.Singleton(
        Database,
        url=config.database_url,
        schema=config.DB_SCHEMA,
        pool_size=config.DB_POOL_SIZE,
        max_overflow=config.DB_MAX_OVERFLOW,
        statement_timeout_ms=config.DB_STATEMENT_TIMEOUT_MS,
    )
    uow = providers.Factory(UnitOfWork, db=db)

    user_profile = providers.Container(UserProfileContainer, db=db, uow=uow)

    favorite_places = providers.Container(
        FavoritePlacesContainer,
        db=db,
        uow=uow,
        user_profile_use_cases=user_profile.use_cases,
    )
