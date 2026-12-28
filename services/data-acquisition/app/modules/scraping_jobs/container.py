"""
DEPENDENCY INJECTION: decides which class implements each port and builds the use cases.

The use cases only know the ports (`ScrapingJobRepository`, `EventPublisher`); this file plugs in the real
classes. To use another implementation, change it here only. `db` and `uow` come from the root
container (app/container.py).
"""

from dependency_injector import containers, providers
from platform_kit.database import Database, UnitOfWork

from app.modules.discovery.public import DiscoveryUseCases
from app.modules.scraping_jobs.application.use_cases import (
    ParentExecutionUseCases,
    RunScrapingScheduleNow,
    ScrapingJobUseCases,
    ScrapingScheduleUseCases,
)
from app.modules.scraping_jobs.infrastructure.arq_parent_execution_queue import ArqParentExecutionQueue
from app.modules.scraping_jobs.infrastructure.facility_discovery_adapter import DiscoveryFacilityDiscoveryAdapter
from app.modules.scraping_jobs.infrastructure.facility_persistence_adapter import (
    SourceRegistryFacilityPersistenceAdapter,
)
from app.modules.scraping_jobs.infrastructure.gn_division_group_adapter import DiscoveryGnDivisionGroupAdapter
from app.modules.scraping_jobs.infrastructure.logging_event_publisher import LoggingEventPublisher
from app.modules.scraping_jobs.infrastructure.persistence.sqlalchemy_discovery_snapshot_repository import (
    SqlAlchemyDiscoverySnapshotRepository,
)
from app.modules.scraping_jobs.infrastructure.persistence.sqlalchemy_scraping_job_repository import (
    SqlAlchemyJobAttemptRepository,
    SqlAlchemyParentExecutionRepository,
    SqlAlchemyScheduleOccurrenceRepository,
    SqlAlchemyScrapingJobRepository,
    SqlAlchemyScrapingScheduleRepository,
)
from app.modules.scraping_jobs.infrastructure.place_discovery_adapter import DiscoveryPlaceDiscoveryAdapter
from app.modules.source_registry.public import SourceRegistryUseCases


class ScrapingJobsContainer(containers.DeclarativeContainer):
    db = providers.Dependency(instance_of=Database)
    uow = providers.Dependency(instance_of=UnitOfWork)
    discovery_use_cases = providers.Dependency(instance_of=DiscoveryUseCases)
    source_registry_use_cases = providers.Dependency(instance_of=SourceRegistryUseCases)

    # Port -> implementation
    scraping_job_repository = providers.Factory(SqlAlchemyScrapingJobRepository, session=db.provided.scoped_session)
    scraping_schedule_repository = providers.Factory(
        SqlAlchemyScrapingScheduleRepository,
        session=db.provided.scoped_session,
    )
    parent_execution_repository = providers.Factory(
        SqlAlchemyParentExecutionRepository,
        session=db.provided.scoped_session,
    )
    job_attempt_repository = providers.Factory(SqlAlchemyJobAttemptRepository, session=db.provided.scoped_session)
    discovery_snapshot_repository = providers.Factory(
        SqlAlchemyDiscoverySnapshotRepository,
        source_registry=source_registry_use_cases,
    )
    schedule_occurrence_repository = providers.Factory(
        SqlAlchemyScheduleOccurrenceRepository,
        session=db.provided.scoped_session,
    )
    events = providers.Factory(LoggingEventPublisher, uow=uow)
    parent_execution_queue = providers.Factory(ArqParentExecutionQueue, uow=uow)
    facility_discovery = providers.Factory(DiscoveryFacilityDiscoveryAdapter, discovery=discovery_use_cases)
    place_discovery = providers.Factory(DiscoveryPlaceDiscoveryAdapter, discovery=discovery_use_cases)
    gn_group_provider = providers.Factory(DiscoveryGnDivisionGroupAdapter, discovery=discovery_use_cases)
    facility_persistence = providers.Factory(
        SourceRegistryFacilityPersistenceAdapter, source_registry=source_registry_use_cases
    )

    # Used by router.py as Provide["scraping_jobs.use_cases"].
    use_cases = providers.Factory(
        ScrapingJobUseCases,
        repository=scraping_job_repository,
        attempt_repository=job_attempt_repository,
        events=events,
        discovery=facility_discovery,
        persistence=facility_persistence,
    )
    scraping_schedule_use_cases = providers.Factory(
        ScrapingScheduleUseCases,
        repository=scraping_schedule_repository,
        occurrence_repository=schedule_occurrence_repository,
        gn_group_provider=gn_group_provider,
    )
    parent_execution_use_cases = providers.Factory(
        ParentExecutionUseCases,
        repository=parent_execution_repository,
        scraping_job_repository=scraping_job_repository,
        occurrence_repository=schedule_occurrence_repository,
        events=events,
        discovery_snapshot_repository=discovery_snapshot_repository,
        job_use_cases=use_cases,
        schedule_repository=scraping_schedule_repository,
        place_discovery=place_discovery,
    )
    run_schedule_now_use_cases = providers.Factory(
        RunScrapingScheduleNow,
        repository=scraping_schedule_repository,
        parent_execution_repository=parent_execution_repository,
        events=events,
        queue=parent_execution_queue,
    )
