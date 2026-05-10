"""HybridRetriever — Antigravity-first with emergency-cache failover.

Decision flow:
1. Query Antigravity with raw_retrieval=True.
2. On timeout / HTTP error / empty result, fall back to emergency_cache.
3. If emergency_cache has no coverage, raise RetrievalUnavailableError —
   the caller (chain.py) decides whether to abort or proceed degraded.
"""

import logging
from time import perf_counter

import httpx

from criticalcare.models.patient import PatientContext
from criticalcare.models.retrieval import RetrievalResult
from criticalcare.retrieval.antigravity import AntigravityProvider
from criticalcare.retrieval.base import RetrievalUnavailableError
from criticalcare.retrieval.emergency_cache import EmergencyCache

logger = logging.getLogger(__name__)


def infer_domain(ctx: PatientContext) -> str:
    """Map patient context to an emergency-cache domain hint and Antigravity domain
    parameter. Best-effort string matching — the synthesis prompt has the full
    context regardless."""
    blob = " ".join(
        filter(
            None,
            [
                ctx.drug_in_question or "",
                ctx.diagnosis or "",
                ctx.therapeutic_goal or "",
                " ".join(ctx.current_medications),
            ],
        )
    ).lower()

    if any(k in blob for k in ("vf", "pvt", "asystole", "pea", "cardiac arrest", "acls")):
        return "acls"
    if any(k in blob for k in ("intubation", "rsi", "rapid sequence", "induction", "paralysis")):
        return "rsi"
    if "anaphylaxis" in blob or "status epilepticus" in blob or "seizure" in blob:
        return "anaphylaxis_status"
    if "hyperkalemia" in blob or "hyperk" in blob:
        return "hyperkalemia"
    if any(k in blob for k in ("pressor", "phenylephrine", "push dose")):
        return "push_dose_pressors"
    if any(k in blob for k in ("sepsis", "pneumonia", "infection", "bacteremia", "vap")):
        return "antimicrobial"
    if any(k in blob for k in ("propofol", "dexmedetomidine", "midazolam", "fentanyl")):
        return "sedation_analgesia"
    if any(k in blob for k in ("heparin", "warfarin", "argatroban", "enoxaparin", "doac")):
        return "anticoagulation"
    return "general"


class HybridRetriever:
    def __init__(
        self,
        antigravity: AntigravityProvider | None = None,
        emergency_cache: EmergencyCache | None = None,
    ):
        self.antigravity = antigravity or AntigravityProvider()
        self.emergency_cache = emergency_cache or EmergencyCache()

    async def retrieve(self, ctx: PatientContext) -> RetrievalResult:
        domain = infer_domain(ctx)
        drug = ctx.drug_in_question or ""
        indication = ctx.diagnosis or ctx.therapeutic_goal

        t0 = perf_counter()

        try:
            chunks = await self.antigravity.retrieve(
                drug=drug,
                indication=indication,
                domain=domain,
                top_k=5,
            )
            if chunks:
                return RetrievalResult(
                    chunks=chunks,
                    source="antigravity",
                    degraded=False,
                    latency_ms=(perf_counter() - t0) * 1000,
                )
            logger.warning("Antigravity returned 0 chunks; falling back to emergency_cache")
        except (httpx.TimeoutException, httpx.HTTPError) as e:
            logger.warning("Antigravity unreachable, falling back to emergency_cache: %s", e)

        cached = self.emergency_cache.lookup(drug=drug, domain_hint=domain)
        if not cached:
            raise RetrievalUnavailableError(
                f"Antigravity unreachable and no emergency_cache coverage for "
                f"drug={drug!r} domain={domain!r}. Cannot safely produce an "
                f"evidence-grounded recommendation."
            )

        return RetrievalResult(
            chunks=cached,
            source="emergency_cache",
            degraded=True,
            latency_ms=(perf_counter() - t0) * 1000,
        )

    async def antigravity_available(self) -> bool:
        return await self.antigravity.is_available()
