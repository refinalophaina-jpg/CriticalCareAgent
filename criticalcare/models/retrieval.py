"""Retrieval data models — what comes back from Antigravity or the emergency cache."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class RetrievedChunk(BaseModel):
    """A single raw evidence excerpt. Verbatim text from Antigravity Pinecone or emergency cache."""

    excerpt_id: str = Field(..., description="Stable identifier for traceability in citations")
    text: str = Field(..., description="Verbatim excerpt — never LLM-summarized")
    source: str = Field(..., description="Label, e.g. 'IDSA 2023 VAP Guideline'")
    # Free string — Antigravity metadata may use any value; "guideline" is the current default.
    evidence_type: str
    year: int | None = None
    pmid: str | None = None
    doi: str | None = None
    relevance_score: float | None = None

    @field_validator("pmid", "doi", mode="before")
    @classmethod
    def _empty_str_to_none(cls, v: object) -> object:
        return None if v == "" else v


class RetrievalResult(BaseModel):
    chunks: list[RetrievedChunk]
    source: Literal["antigravity", "emergency_cache"]
    degraded: bool = Field(
        False, description="True when served from local fallback — surface to user"
    )
    latency_ms: float | None = None
