"""Retrieval data models — what comes back from Antigravity or the emergency cache."""

from typing import Literal

from pydantic import BaseModel, Field


class RetrievedChunk(BaseModel):
    """A single raw evidence excerpt. Verbatim text from Antigravity Pinecone or emergency cache."""

    excerpt_id: str = Field(..., description="Stable identifier for traceability in citations")
    text: str = Field(..., description="Verbatim excerpt — never LLM-summarized")
    source: str = Field(..., description="Label, e.g. 'IDSA 2023 VAP Guideline'")
    evidence_type: Literal[
        "meta_analysis",
        "systematic_review",
        "RCT",
        "PK_study",
        "observational",
        "guideline",
        "case_series",
        "package_insert",
        "expert_opinion",
        "emergency_cache",
    ]
    year: int | None = None
    pmid: str | None = None
    doi: str | None = None
    relevance_score: float | None = None


class RetrievalResult(BaseModel):
    chunks: list[RetrievedChunk]
    source: Literal["antigravity", "emergency_cache"]
    degraded: bool = Field(
        False, description="True when served from local fallback — surface to user"
    )
    latency_ms: float | None = None
