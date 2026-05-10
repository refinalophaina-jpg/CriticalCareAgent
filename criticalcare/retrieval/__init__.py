"""Retrieval layer. Antigravity Optiplex is the primary knowledge source;
emergency_cache provides life-safety fallback for ACLS/RSI/push-dose pressors
when the Optiplex is unreachable.
"""

from criticalcare.retrieval.antigravity import AntigravityProvider
from criticalcare.retrieval.base import KnowledgeSourceProvider, RetrievalUnavailableError
from criticalcare.retrieval.emergency_cache import EmergencyCache
from criticalcare.retrieval.hybrid_retriever import HybridRetriever

__all__ = [
    "AntigravityProvider",
    "EmergencyCache",
    "HybridRetriever",
    "KnowledgeSourceProvider",
    "RetrievalUnavailableError",
]
