"""LLMProvider ABC. Concrete adapters live alongside this module."""

from abc import ABC, abstractmethod
from typing import Any

from pydantic import BaseModel


class LLMResponse(BaseModel):
    text: str
    model: str
    input_tokens: int | None = None
    output_tokens: int | None = None


class LLMProvider(ABC):
    """Common interface across Anthropic, OpenAI, Gemini.

    Two methods:
    - complete(): free-text completion (used for the extraction step's structured-JSON
      output via prompt instruction; also for ad-hoc calls).
    - complete_structured(): native JSON-Schema enforcement. Used for the synthesis
      step where the response must validate against ClinicalResponse.
    """

    name: str
    model: str

    @abstractmethod
    async def complete(
        self,
        system_prompt: str,
        user_message: str,
        temperature: float = 0.1,
        max_tokens: int = 4096,
    ) -> LLMResponse: ...

    @abstractmethod
    async def complete_structured(
        self,
        system_prompt: str,
        user_message: str,
        response_schema: dict[str, Any],
        schema_name: str,
        temperature: float = 0.0,
        max_tokens: int = 8192,
    ) -> dict[str, Any]:
        """Returns a parsed dict that validates against `response_schema`.

        Implementations should use each provider's native structured-output feature:
        - Anthropic: tool_use with input_schema, tool_choice forced.
        - OpenAI: response_format json_schema with strict=True.
        - Gemini: response_mime_type + response_schema.
        """
        ...
