"""PORT: persists extracted knowledge triples into the graph database (Neo4j)."""

from abc import ABC, abstractmethod
from collections.abc import Sequence

from app.modules.source_registry.domain.value_objects import KnowledgeTriple


class GraphRepository(ABC):
    @abstractmethod
    async def ensure_constraints(self) -> None:
        """Creates uniqueness constraints and indexes idempotently."""

    @abstractmethod
    async def upsert_triples(self, triples: Sequence[KnowledgeTriple]) -> None:
        """Idempotently merges nodes and relationships into the graph database."""
