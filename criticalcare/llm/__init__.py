"""Provider-agnostic LLM layer. Switch providers via the LLM_PROVIDER env var."""

from criticalcare.llm.base import LLMProvider, LLMResponse
from criticalcare.llm.factory import get_provider

__all__ = ["LLMProvider", "LLMResponse", "get_provider"]
