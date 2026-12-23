from dependency_injector import containers, providers
from platform_kit.database import Database, UnitOfWork

from app.core.config import config
from app.modules.discovery.container import DiscoveryContainer
from app.modules.scraping_jobs.container import ScrapingJobsContainer
from app.modules.source_registry.container import SourceRegistryContainer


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

    source_registry = providers.Container(SourceRegistryContainer, db=db, uow=uow)
    discovery = providers.Container(DiscoveryContainer, db=db, source_registry_use_cases=source_registry.use_cases)
    scraping_jobs = providers.Container(
        ScrapingJobsContainer,
        db=db,
        uow=uow,
        discovery_use_cases=discovery.use_cases,
        source_registry_use_cases=source_registry.use_cases,
    )
