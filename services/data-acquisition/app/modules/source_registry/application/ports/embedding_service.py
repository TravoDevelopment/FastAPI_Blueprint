"""PORT: generates vector embeddings for typed property specs."""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass

from app.modules.source_registry.domain.value_objects import EmbeddingType, PropertyEmbeddingSpec


@dataclass(frozen=True, slots=True)
class GeneratedEmbedding:
    """One generated vector paired with its property and embedding type metadata."""

    property_name: str
    embedding_type: EmbeddingType
    model_name: str
    vector: list[float]


class EmbeddingService(ABC):
    @abstractmethod
    async def embed_specs(self, specs: Sequence[PropertyEmbeddingSpec]) -> list[GeneratedEmbedding]:
        """Generates embeddings for each property specification."""
