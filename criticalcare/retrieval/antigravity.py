"""Antigravity Optiplex client — the primary knowledge source.

Critical: this client requests `raw_retrieval=True` so Antigravity returns
verbatim Pinecone excerpts instead of LLM-synthesized summaries. Reading
already-synthesized text through another LLM compounds hallucination risk.
"""

import logging

import httpx

from criticalcare.config import settings
from criticalcare.models.retrieval import RetrievedChunk
from criticalcare.retrieval.base import KnowledgeSourceProvider

logger = logging.getLogger(__name__)


class AntigravityProvider(KnowledgeSourceProvider):
    name = "antigravity"
    priority = 100

    def __init__(
        self,
        url: str | None = None,
        api_key: str | None = None,
        timeout_sec: float | None = None,
    ):
        self.url = (url or settings.antigravity_url).rstrip("/")
        self.api_key = api_key if api_key is not None else settings.antigravity_api_key
        self.timeout_sec = timeout_sec if timeout_sec is not None else settings.antigravity_timeout_sec

    def _headers(self) -> dict[str, str]:
        h = {"Content-Type": "application/json"}
        if self.api_key:
            h["X-API-Key"] = self.api_key
        return h

    async def retrieve(
        self,
        drug: str,
        indication: str | None,
        domain: str | None,
        top_k: int = 5,
    ) -> list[RetrievedChunk]:
        payload = {
            "drug": drug,
            "indication": indication,
            "domain": domain,
            "top_k": top_k,
            "raw_retrieval": True,
        }
        async with httpx.AsyncClient(timeout=self.timeout_sec) as client:
            resp = await client.post(
                f"{self.url}/retrieve", json=payload, headers=self._headers()
            )
            resp.raise_for_status()
            data = resp.json()

        chunks: list[RetrievedChunk] = []
        for c in data.get("chunks", []):
            try:
                chunks.append(RetrievedChunk(**c))
            except (TypeError, ValueError) as e:
                logger.warning("Skipping malformed Antigravity chunk: %s", e)
        return chunks

    async def is_available(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=1.0) as client:
                resp = await client.get(f"{self.url}/health", headers=self._headers())
                return resp.status_code == 200
        except (httpx.HTTPError, httpx.TimeoutException):
            return False
