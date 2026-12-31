"""TripleExtractor adapter producing structural and LLM-extracted semantic triples."""

import json
import re
from typing import Any

import httpx

from app.core.config import config
from app.modules.source_registry.application.ports import (
    DestinationIndexingContext,
    FacilityIndexingContext,
    TripleExtractor,
)
from app.modules.source_registry.domain.value_objects import KnowledgeTriple

_PREDICATE_RE = re.compile(r"[^A-Z0-9_]")


def _sanitize_predicate(raw: str) -> str:
    cleaned = _PREDICATE_RE.sub("_", raw.strip().upper()).strip("_")
    return cleaned or "RELATED_TO"


class LlmTripleExtractor(TripleExtractor):
    """Builds deterministic structural triples and enriches them with LLM document triples when configured."""

    async def extract_from_destination(self, context: DestinationIndexingContext) -> list[KnowledgeTriple]:
        dest = context.destination
        dest_id = str(dest.id)
        triples: list[KnowledgeTriple] = []

        for category in context.categories:
            triples.append(
                KnowledgeTriple(
                    subject_label="Destination",
                    subject_id=dest_id,
                    predicate="IN_CATEGORY",
                    object_label="Category",
                    object_id_or_value=str(category.id),
                    properties={"code": category.code, "name": category.name},
                )
            )
        for ref in context.source_references:
            triples.append(
                KnowledgeTriple(
                    subject_label="Destination",
                    subject_id=dest_id,
                    predicate="CITED_BY",
                    object_label="SourceReference",
                    object_id_or_value=ref.url.value,
                    properties={"verification_status": ref.verification_status.value},
                )
            )

        text = "\n".join(f"{k}: {v}" for k, v in dest.description.items() if str(v).strip())
        if text:
            triples.extend(
                await self._extract_semantic_triples(
                    subject_label="Destination",
                    subject_id=dest_id,
                    subject_name=dest.name.value,
                    text=text,
                )
            )
        return triples

    async def extract_from_facility(self, context: FacilityIndexingContext) -> list[KnowledgeTriple]:
        fac = context.facility
        fac_id = str(fac.id)
        triples: list[KnowledgeTriple] = []

        for link in context.approved_destination_links:
            triples.append(
                KnowledgeTriple(
                    subject_label="Destination",
                    subject_id=str(link.destination_id),
                    predicate="HAS_FACILITY",
                    object_label="Facility",
                    object_id_or_value=fac_id,
                    properties={
                        "distance_meters": link.distance_meters,
                        "distance_type": link.distance_type,
                    },
                )
            )
        for category in context.categories:
            triples.append(
                KnowledgeTriple(
                    subject_label="Facility",
                    subject_id=fac_id,
                    predicate="IN_CATEGORY",
                    object_label="Category",
                    object_id_or_value=str(category.id),
                    properties={"code": category.code, "name": category.name},
                )
            )
        for ref in context.source_references:
            triples.append(
                KnowledgeTriple(
                    subject_label="Facility",
                    subject_id=fac_id,
                    predicate="CITED_BY",
                    object_label="SourceReference",
                    object_id_or_value=ref.url.value,
                    properties={"verification_status": ref.verification_status.value},
                )
            )

        text = "\n".join(f"{k}: {v}" for k, v in fac.details.items() if str(v).strip())
        if text:
            triples.extend(
                await self._extract_semantic_triples(
                    subject_label="Facility",
                    subject_id=fac_id,
                    subject_name=fac.name.value,
                    text=text,
                )
            )
        return triples

    async def _extract_semantic_triples(
        self,
        *,
        subject_label: str,
        subject_id: str,
        subject_name: str,
        text: str,
    ) -> list[KnowledgeTriple]:
        if config.LLM_API_KEY is None:
            return []
        url = f"{config.LLM_BASE_URL.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {config.LLM_API_KEY.get_secret_value()}",
            "Content-Type": "application/json",
        }
        prompt = (
            "Extract concise knowledge triples from the text below. "
            'Return ONLY JSON: {"triples": [{"predicate": "UPPER_SNAKE_CASE", "object": "short entity or value"}]}.\n'
            f"Subject: {subject_name}\nText:\n{text[:3000]}"
        )
        payload: dict[str, Any] = {
            "model": config.LLM_MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0,
            "response_format": {"type": "json_object"},
        }
        try:
            async with httpx.AsyncClient(timeout=config.LLM_TIMEOUT_SECONDS) as client:
                response = await client.post(url, headers=headers, json=payload)
                response.raise_for_status()
                content = response.json()["choices"][0]["message"]["content"]
                parsed = json.loads(content)
        except (httpx.HTTPError, KeyError, IndexError, ValueError):
            return []

        results: list[KnowledgeTriple] = []
        for item in parsed.get("triples", []):
            obj = str(item.get("object", "")).strip()
            pred = str(item.get("predicate", "")).strip()
            if obj and pred:
                results.append(
                    KnowledgeTriple(
                        subject_label=subject_label,
                        subject_id=subject_id,
                        predicate=_sanitize_predicate(pred),
                        object_label="Concept",
                        object_id_or_value=obj[:200],
                    )
                )
        return results
