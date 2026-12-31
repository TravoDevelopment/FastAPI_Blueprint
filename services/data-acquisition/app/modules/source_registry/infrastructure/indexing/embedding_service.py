"""EmbeddingService adapter using an OpenAI-compatible /embeddings endpoint."""

from collections.abc import Sequence

import httpx

from app.core.config import config
from app.modules.source_registry.application.ports import EmbeddingService, GeneratedEmbedding
from app.modules.source_registry.domain.exceptions import EmbeddingGenerationError
from app.modules.source_registry.domain.value_objects import PropertyEmbeddingSpec


class OpenAIEmbeddingService(EmbeddingService):
    async def embed_specs(self, specs: Sequence[PropertyEmbeddingSpec]) -> list[GeneratedEmbedding]:
        if not specs:
            return []
        api_key = config.EMBEDDING_API_KEY or config.LLM_API_KEY
        if api_key is None:
            raise EmbeddingGenerationError("Embedding API key is not configured")

        inputs = [spec.text_input for spec in specs]
        url = f"{config.EMBEDDING_BASE_URL.rstrip('/')}/embeddings"
        headers = {
            "Authorization": f"Bearer {api_key.get_secret_value()}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": config.EMBEDDING_MODEL,
            "input": inputs,
            "dimensions": config.EMBEDDING_DIMENSIONS,
        }
        try:
            async with httpx.AsyncClient(timeout=config.EMBEDDING_TIMEOUT_SECONDS) as client:
                response = await client.post(url, headers=headers, json=payload)
                response.raise_for_status()
                body = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise EmbeddingGenerationError(f"Failed to generate embeddings: {exc}") from exc

        data = body.get("data", [])
        if len(data) != len(specs):
            raise EmbeddingGenerationError(f"Expected {len(specs)} embeddings from provider, got {len(data)}")

        sorted_data = sorted(data, key=lambda item: int(item.get("index", 0)))
        return [
            GeneratedEmbedding(
                property_name=spec.property_name,
                embedding_type=spec.embedding_type,
                model_name=config.EMBEDDING_MODEL,
                vector=[float(v) for v in item["embedding"]],
            )
            for spec, item in zip(specs, sorted_data, strict=True)
        ]
