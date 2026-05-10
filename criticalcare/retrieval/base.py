"""KnowledgeSourceProvider ABC — extension point for new evidence sources.

Adding a new source (e.g., FHIR EHR, formulary DB) means writing a class that
implements this interface and registering it in the hybrid retriever. The
reasoning chain stays untouched.
"""

from abc import ABC, abstractmethod

from criticalcare.models.retrieval import RetrievedChunk


class RetrievalUnavailableError(RuntimeError):
    """Raised when no knowledge source can serve the query — primary failed and
    no cached fallback matched. Caller decides how to surface this."""


class KnowledgeSourceProvider(ABC):
    name: str
    priority: int = 10

    @abstractmethod
    async def retrieve(
        self,
        drug: str,
        indication: str | None,
        domain: str | None,
        top_k: int = 5,
    ) -> list[RetrievedChunk]: ...

    @abstractmethod
    async def is_available(self) -> bool:
        """Cheap health probe — used by /health endpoint and degraded-mode detection."""
        ...
