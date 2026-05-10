"""Step 2 — single combined synthesis call.

Merges what would have been separate reasoning + critique + output passes into
one structured-output call. The required JSON fields force chain-of-thought and
self-critique inside the same response, eliminating round-trip latency.
"""

import logging

from pydantic import ValidationError
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from criticalcare.llm.base import LLMProvider
from criticalcare.models.patient import PatientContext
from criticalcare.models.pharmacotherapy import ClinicalResponse
from criticalcare.models.retrieval import RetrievedChunk
from criticalcare.reasoning.prompts.synthesis import (
    SYNTHESIS_SYSTEM_PROMPT,
    build_synthesis_user_message,
    synthesis_schema,
)

logger = logging.getLogger(__name__)


class SynthesisStep:
    def __init__(self, provider: LLMProvider):
        self.provider = provider
        self._schema = synthesis_schema(ClinicalResponse.model_json_schema())

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=0.5, max=4),
        retry=retry_if_exception_type((ValidationError, RuntimeError)),
        reraise=True,
    )
    async def synthesize(
        self,
        query: str,
        ctx: PatientContext,
        chunks: list[RetrievedChunk],
        degraded: bool = False,
        conversation_history: str | None = None,
    ) -> ClinicalResponse:
        user_msg = build_synthesis_user_message(
            query=query,
            ctx=ctx,
            chunks=chunks,
            degraded=degraded,
            conversation_history=conversation_history,
        )
        result = await self.provider.complete_structured(
            system_prompt=SYNTHESIS_SYSTEM_PROMPT,
            user_message=user_msg,
            response_schema=self._schema,
            schema_name="ClinicalResponse",
            temperature=0.0,
            max_tokens=8192,
        )
        response = ClinicalResponse.model_validate(result)
        if degraded and not response.degraded_mode:
            response = response.model_copy(update={"degraded_mode": True})
        return response
