"""PharmacotherapyReasoningChain — the orchestrator.

Flow:
1. Step 1 extracts PatientContext from the query (LLM, ~1.5 s).
2. PK calculators (deterministic, sync) and Antigravity retrieval run in parallel
   via asyncio.gather (gated by the slower of the two — typically Antigravity at
   ~2 s, since PK math is microseconds).
3. Step 2 synthesizes the ClinicalResponse (LLM, ~3 s).
4. SafetyFlagDetector runs deterministic rule checks.
5. Disclaimer is injected.
6. Audit log records the turn.

Total latency budget: ~7 s typical, ~5 s on emergency-cache fast path.
"""

import asyncio
import logging
from time import perf_counter

from criticalcare.llm.base import LLMProvider
from criticalcare.llm.factory import get_provider
from criticalcare.models.pharmacotherapy import ClinicalResponse
from criticalcare.reasoning.steps.step1_extraction import ExtractionStep
from criticalcare.reasoning.steps.step2_synthesis import SynthesisStep
from criticalcare.retrieval.hybrid_retriever import HybridRetriever
from criticalcare.safety.audit_log import AuditLog
from criticalcare.safety.disclaimer import inject_disclaimer
from criticalcare.safety.flags import SafetyFlagDetector
from criticalcare.utils.conversation_buffer import ConversationBuffer
from criticalcare.utils.pk_calculators import compute_pk_facts

logger = logging.getLogger(__name__)


class PharmacotherapyReasoningChain:
    def __init__(
        self,
        provider: LLMProvider | None = None,
        retriever: HybridRetriever | None = None,
        safety: SafetyFlagDetector | None = None,
        audit: AuditLog | None = None,
    ):
        self.provider = provider or get_provider()
        self.step1 = ExtractionStep(self.provider)
        self.step2 = SynthesisStep(self.provider)
        self.retriever = retriever or HybridRetriever()
        self.safety = safety or SafetyFlagDetector()
        self.audit = audit or AuditLog()

    async def run(
        self,
        query: str,
        conversation: ConversationBuffer | None = None,
    ) -> ClinicalResponse:
        t0 = perf_counter()

        prior_context_str = conversation.to_prompt_context() if conversation else None

        ctx = await self.step1.extract(query, prior_context=prior_context_str)
        t_extract = perf_counter()

        pk_task: asyncio.Task = asyncio.create_task(
            asyncio.to_thread(compute_pk_facts, ctx)
        )
        retrieval_task: asyncio.Task = asyncio.create_task(self.retriever.retrieve(ctx))
        pk_facts, retrieval = await asyncio.gather(pk_task, retrieval_task)
        t_parallel = perf_counter()

        ctx = ctx.with_pk(pk_facts)

        response = await self.step2.synthesize(
            query=query,
            ctx=ctx,
            chunks=retrieval.chunks,
            degraded=retrieval.degraded,
            conversation_history=prior_context_str,
        )
        t_synth = perf_counter()

        # Defense in depth: the chain itself enforces degraded_mode propagation
        # so a misbehaving synthesis step cannot hide a fallback from the user.
        if retrieval.degraded and not response.degraded_mode:
            response = response.model_copy(update={"degraded_mode": True})

        response = self.safety.scan(response)
        response = inject_disclaimer(response)
        t_done = perf_counter()

        response = response.model_copy(update={"latency_ms": (t_done - t0) * 1000})

        if conversation is not None:
            conversation.add_turn(query, response)

        self.audit.log(
            query=query,
            response=response,
            timings_ms={
                "extraction": (t_extract - t0) * 1000,
                "pk_and_retrieval_parallel": (t_parallel - t_extract) * 1000,
                "synthesis": (t_synth - t_parallel) * 1000,
                "safety_and_disclaimer": (t_done - t_synth) * 1000,
                "total": (t_done - t0) * 1000,
            },
        )

        return response
