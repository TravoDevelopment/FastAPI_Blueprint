"""Neo4j Aura / Bolt GraphRepository adapter using idempotent MERGE operations."""

from collections.abc import Sequence

from neo4j import AsyncDriver, AsyncGraphDatabase
from neo4j.exceptions import Neo4jError

from app.core.config import config
from app.modules.source_registry.application.ports import GraphRepository
from app.modules.source_registry.domain.exceptions import GraphIndexingError
from app.modules.source_registry.domain.value_objects import KnowledgeTriple

_CONSTRAINTS = (
    "CREATE CONSTRAINT destination_id_unique IF NOT EXISTS FOR (d:Destination) REQUIRE d.id IS UNIQUE",
    "CREATE CONSTRAINT facility_id_unique IF NOT EXISTS FOR (f:Facility) REQUIRE f.id IS UNIQUE",
    "CREATE CONSTRAINT category_id_unique IF NOT EXISTS FOR (c:Category) REQUIRE c.id IS UNIQUE",
    "CREATE CONSTRAINT source_ref_url_unique IF NOT EXISTS FOR (s:SourceReference) REQUIRE s.url IS UNIQUE",
    "CREATE CONSTRAINT concept_name_unique IF NOT EXISTS FOR (n:Concept) REQUIRE n.name IS UNIQUE",
)

_ID_KEY_BY_LABEL = {
    "Destination": "id",
    "Facility": "id",
    "Category": "id",
    "SourceReference": "url",
    "Concept": "name",
}


class Neo4jGraphRepository(GraphRepository):
    """Persists KnowledgeTriples into Neo4j / Neo4j Aura without destructive resets."""

    def __init__(self, driver: AsyncDriver | None = None) -> None:
        self._driver = driver

    def _get_driver(self) -> AsyncDriver:
        if self._driver is not None:
            return self._driver
        if not config.NEO4J_URI or config.NEO4J_PASSWORD is None:
            raise GraphIndexingError("Neo4j URI and password must be configured")
        self._driver = AsyncGraphDatabase.driver(
            config.NEO4J_URI,
            auth=(config.NEO4J_USERNAME, config.NEO4J_PASSWORD.get_secret_value()),
        )
        return self._driver

    async def close(self) -> None:
        if self._driver is not None:
            await self._driver.close()
            self._driver = None

    async def ensure_constraints(self) -> None:
        driver = self._get_driver()
        try:
            async with driver.session(database=config.NEO4J_DATABASE) as session:
                for stmt in _CONSTRAINTS:
                    await session.run(stmt)
        except Neo4jError as exc:
            raise GraphIndexingError(f"Failed to ensure Neo4j constraints: {exc}") from exc

    async def upsert_triples(self, triples: Sequence[KnowledgeTriple]) -> None:
        if not triples:
            return
        driver = self._get_driver()
        try:
            async with driver.session(database=config.NEO4J_DATABASE) as session:
                for triple in triples:
                    subj_key = _ID_KEY_BY_LABEL.get(triple.subject_label, "id")
                    obj_key = _ID_KEY_BY_LABEL.get(triple.object_label, "name")
                    cypher = (
                        f"MERGE (s:{triple.subject_label} {{{subj_key}: $subject_id}}) "
                        f"MERGE (o:{triple.object_label} {{{obj_key}: $object_id}}) "
                        f"MERGE (s)-[r:{triple.predicate}]->(o) "
                        "SET r += $props"
                    )
                    await session.run(
                        cypher,
                        subject_id=triple.subject_id,
                        object_id=triple.object_id_or_value,
                        props=dict(triple.properties),
                    )
        except Neo4jError as exc:
            raise GraphIndexingError(f"Failed to upsert triples in Neo4j: {exc}") from exc
