"""
DEPENDENCY INJECTION: decides which class implements each port and builds the use cases.

The use cases only know the ports (`SourceRegistryRepository`, `EventPublisher`, etc.); this file
plugs in the real classes. `db` and `uow` come from the root container (app/container.py).
"""

from dependency_injector import containers, providers
from platform_kit.database import Database, UnitOfWork

from app.modules.source_registry.application.use_cases import SourceRegistryUseCases
from app.modules.source_registry.infrastructure.indexing.embedding_service import OpenAIEmbeddingService
from app.modules.source_registry.infrastructure.indexing.neo4j_graph_repository import Neo4jGraphRepository
from app.modules.source_registry.infrastructure.indexing.triple_extractor import LlmTripleExtractor
from app.modules.source_registry.infrastructure.messaging.outbox_publisher import OutboxPublisher
from app.modules.source_registry.infrastructure.messaging.outbox_repository import SqlAlchemyOutboxRepository
from app.modules.source_registry.infrastructure.persistence.sqlalchemy_source_registry_repository import (
    SqlAlchemySourceRegistryRepository,
)


class SourceRegistryContainer(containers.DeclarativeContainer):
    db = providers.Dependency(instance_of=Database)
    uow = providers.Dependency(instance_of=UnitOfWork)

    # Port -> implementation
    repository = providers.Factory(SqlAlchemySourceRegistryRepository, session=db.provided.scoped_session)
    outbox_repository = providers.Factory(SqlAlchemyOutboxRepository, session=db.provided.scoped_session)
    events = providers.Factory(OutboxPublisher, uow=uow, outbox=outbox_repository)
    embedding_service = providers.Factory(OpenAIEmbeddingService)
    triple_extractor = providers.Factory(LlmTripleExtractor)
    graph_repository = providers.Singleton(Neo4jGraphRepository)

    # Used by router.py as Provide["source_registry.use_cases"]
    use_cases = providers.Factory(
        SourceRegistryUseCases,
        repository=repository,
        events=events,
        embedding_service=embedding_service,
        triple_extractor=triple_extractor,
        graph_repository=graph_repository,
        outbox_repository=outbox_repository,
    )
