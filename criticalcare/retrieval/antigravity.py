"""Antigravity Optiplex client — the primary knowledge source.

Critical: this client requests `raw_retrieval=True` so Antigravity returns
verbatim Pinecone excerpts instead of LLM-synthesized summaries. Reading
already-synthesized text through another LLM compounds hallucination risk.
"""

import logging
import re

import httpx
from pydantic import ValidationError

from criticalcare.config import settings
from criticalcare.models.retrieval import RetrievedChunk
from criticalcare.retrieval.base import KnowledgeSourceProvider

logger = logging.getLogger(__name__)

_PMID_FILENAME_RE = re.compile(r"^(\d+)_abstract\.txt$", re.IGNORECASE)


def _is_file_path(s: str) -> bool:
    """Determine if a string is a filesystem path (not a guideline name with slashes)."""
    if s.startswith("/") or s.startswith("\\"):
        return True
    return len(s) > 2 and s[1] == ":"


def _normalize_source(chunk: RetrievedChunk) -> RetrievedChunk:
    """Convert raw file-system paths from Antigravity into readable citation labels.

    Antigravity stores source as the absolute path of the ingested file
    (e.g. /home/olaiya/Antigravity/.../38272210_abstract.txt).  We convert
    that to 'PubMed PMID:38272210' and back-fill the pmid field when it was
    empty, so citations display cleanly and remain traceable.
    """
    source = chunk.source
    pmid = chunk.pmid

    if _is_file_path(source):
        basename = source.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
        m = _PMID_FILENAME_RE.match(basename)
        if m:
            extracted = m.group(1)
            source = f"PubMed PMID:{extracted}"
            if not pmid:
                pmid = extracted
        else:
            dot_pos = basename.rfind(".")
            source = basename[:dot_pos] if dot_pos > 0 else basename

    if source != chunk.source or pmid != chunk.pmid:
        return chunk.model_copy(update={"source": source, "pmid": pmid})
    return chunk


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
                chunks.append(_normalize_source(RetrievedChunk(**c)))
            except (TypeError, ValueError, ValidationError) as e:
                logger.warning("Skipping malformed Antigravity chunk: %s", e)
        return chunks

    async def is_available(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=1.0) as client:
                resp = await client.get(f"{self.url}/health", headers=self._headers())
                return resp.status_code == 200
        except (httpx.HTTPError, httpx.TimeoutException):
            return False
