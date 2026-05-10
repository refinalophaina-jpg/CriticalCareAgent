"""End-to-end chain orchestration test with mocked LLM and retriever.

Verifies the asyncio.gather happy-path flow: extraction -> (PK + retrieval in
parallel) -> synthesis -> safety scan -> disclaimer. Uses pure mocks so no
network is touched.
"""

from unittest.mock import AsyncMock

import pytest

from criticalcare.models.patient import HepaticFunction, PatientContext, RenalFunction
from criticalcare.models.retrieval import RetrievalResult, RetrievedChunk
from criticalcare.reasoning.chain import PharmacotherapyReasoningChain
from criticalcare.reasoning.steps.step1_extraction import ExtractionStep
from criticalcare.reasoning.steps.step2_synthesis import SynthesisStep
from criticalcare.retrieval.hybrid_retriever import HybridRetriever
from criticalcare.safety.audit_log import AuditLog
from criticalcare.safety.flags import SafetyFlagDetector


def _fake_extracted_context() -> PatientContext:
    return PatientContext(
        age=68,
        sex="female",
        weight_actual_kg=71.0,
        height_cm=165.0,
        renal=RenalFunction(scr_mgdl=1.9, on_crrt=True),
        hepatic=HepaticFunction(),
        drug_in_question="meropenem",
        diagnosis="Klebsiella pneumoniae VAP",
        current_medications=["norepinephrine", "propofol"],
        setting="ICU",
    )


def _fake_chunks() -> list[RetrievedChunk]:
    return [
        RetrievedChunk(
            excerpt_id="ag:idsa-vap-2023:1",
            text="For VAP due to Klebsiella spp., meropenem 1-2 g IV q8h with "
            "extended infusion is recommended. Adjust for CRRT to 1 g q12h.",
            source="IDSA 2023 VAP Guideline",
            evidence_type="guideline",
            year=2023,
        )
    ]


@pytest.fixture
def mock_chain(make_clinical_response):
    """Chain with all LLM/retriever calls mocked."""
    extraction = ExtractionStep.__new__(ExtractionStep)
    extraction.extract = AsyncMock(return_value=_fake_extracted_context())

    synthesis = SynthesisStep.__new__(SynthesisStep)
    synthesis.synthesize = AsyncMock(return_value=make_clinical_response(
        drug_name="meropenem", dose="1 g", crcl=20.0,
    ))

    retriever = HybridRetriever.__new__(HybridRetriever)
    retriever.retrieve = AsyncMock(return_value=RetrievalResult(
        chunks=_fake_chunks(), source="antigravity", degraded=False,
    ))

    chain = PharmacotherapyReasoningChain.__new__(PharmacotherapyReasoningChain)
    chain.provider = None  # type: ignore[assignment]
    chain.step1 = extraction
    chain.step2 = synthesis
    chain.retriever = retriever
    chain.safety = SafetyFlagDetector()
    chain.audit = AuditLog(enabled=False)
    return chain


async def test_chain_runs_end_to_end(mock_chain):
    response = await mock_chain.run("68F, 71kg, on CRRT. K. pneumo VAP. Dose meropenem?")

    # Disclaimer was injected
    assert response.disclaimer
    # Latency was recorded
    assert response.latency_ms is not None
    assert response.latency_ms >= 0
    # Schema version preserved
    assert response.response_schema_version == "0.1.0"


async def test_chain_marks_degraded_when_failover(make_clinical_response):
    extraction = ExtractionStep.__new__(ExtractionStep)
    extraction.extract = AsyncMock(return_value=_fake_extracted_context())

    synthesis = SynthesisStep.__new__(SynthesisStep)
    synthesis.synthesize = AsyncMock(return_value=make_clinical_response(
        drug_name="epinephrine"
    ))

    retriever = HybridRetriever.__new__(HybridRetriever)
    retriever.retrieve = AsyncMock(return_value=RetrievalResult(
        chunks=_fake_chunks(), source="emergency_cache", degraded=True,
    ))

    chain = PharmacotherapyReasoningChain.__new__(PharmacotherapyReasoningChain)
    chain.step1 = extraction
    chain.step2 = synthesis
    chain.retriever = retriever
    chain.safety = SafetyFlagDetector()
    chain.audit = AuditLog(enabled=False)

    response = await chain.run("cardiac arrest, dose epi")

    assert response.degraded_mode is True
    assert "DEGRADED MODE" in response.disclaimer
