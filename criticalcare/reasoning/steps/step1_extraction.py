"""Step 1 — extract structured PatientContext from a free-text query.

Uses the LLM's structured-output mechanism. PK derived values are populated
later by deterministic Python (compute_pk_facts) before Step 2.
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
from criticalcare.reasoning.prompts.extraction import (
    EXTRACTION_SYSTEM_PROMPT,
    build_extraction_user_message,
)
from criticalcare.reasoning.prompts.synthesis import synthesis_schema

logger = logging.getLogger(__name__)


class ExtractionStep:
    def __init__(self, provider: LLMProvider):
        self.provider = provider
        self._schema = synthesis_schema(PatientContext.model_json_schema())

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=0.5, max=4),
        retry=retry_if_exception_type((ValidationError, RuntimeError)),
        reraise=True,
    )
    async def extract(self, query: str, prior_context: str | None = None) -> PatientContext:
        user_msg = build_extraction_user_message(query, prior_context=prior_context)
        result = await self.provider.complete_structured(
            system_prompt=EXTRACTION_SYSTEM_PROMPT,
            user_message=user_msg,
            response_schema=self._schema,
            schema_name="PatientContext",
            temperature=0.0,
            max_tokens=2048,
        )
        ctx = PatientContext.model_validate(result)
        ctx = ctx.model_copy(update={"raw_query": query})
        return ctx
