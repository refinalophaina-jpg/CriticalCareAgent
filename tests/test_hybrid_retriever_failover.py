"""HybridRetriever failover tests — the most safety-critical integration logic.

Verifies:
- Antigravity success path returns degraded=False
- Antigravity timeout falls back to emergency_cache with degraded=True
- No coverage in either source raises RetrievalUnavailableError
"""

from unittest.mock import AsyncMock

import httpx
import pytest

from criticalcare.models.patient import PatientContext, RenalFunction
from criticalcare.models.retrieval import RetrievedChunk
from criticalcare.retrieval.antigravity import AntigravityProvider
from criticalcare.retrieval.base import RetrievalUnavailableError
from criticalcare.retrieval.emergency_cache import EmergencyCache
from criticalcare.retrieval.hybrid_retriever import HybridRetriever, infer_domain


@pytest.fixture
def acls_context() -> PatientContext:
    return PatientContext(
        drug_in_question="epinephrine",
        diagnosis="cardiac arrest VF",
        renal=RenalFunction(),
        therapeutic_goal="ACLS",
    )


@pytest.fixture
def antimicrobial_context() -> PatientContext:
    return PatientContext(
        drug_in_question="meropenem",
        diagnosis="VAP K. pneumoniae",
        renal=RenalFunction(),
    )


@pytest.fixture
def uncovered_context() -> PatientContext:
    return PatientContext(
        drug_in_question="rituximab",
        diagnosis="diffuse large B-cell lymphoma",
        renal=RenalFunction(),
    )


def test_infer_domain_acls(acls_context):
    assert infer_domain(acls_context) == "acls"


def test_infer_domain_antimicrobial(antimicrobial_context):
    assert infer_domain(antimicrobial_context) == "antimicrobial"


async def test_happy_path_returns_antigravity_chunks(acls_context):
    ag = AntigravityProvider()
    fake_chunks = [
        RetrievedChunk(
            excerpt_id="ag:1",
            text="Epinephrine 1 mg IV/IO every 3-5 min for cardiac arrest.",
            source="AHA ACLS 2020",
            evidence_type="guideline",
            year=2020,
        )
    ]
    ag.retrieve = AsyncMock(return_value=fake_chunks)

    retriever = HybridRetriever(antigravity=ag, emergency_cache=EmergencyCache())
    result = await retriever.retrieve(acls_context)

    assert result.source == "antigravity"
    assert result.degraded is False
    assert result.chunks == fake_chunks


async def test_timeout_falls_back_to_emergency_cache(acls_context):
    ag = AntigravityProvider()
    ag.retrieve = AsyncMock(
        side_effect=httpx.TimeoutException("Antigravity timed out")
    )

    retriever = HybridRetriever(antigravity=ag, emergency_cache=EmergencyCache())
    result = await retriever.retrieve(acls_context)

    assert result.source == "emergency_cache"
    assert result.degraded is True
    assert any("epinephrine" in c.excerpt_id.lower() for c in result.chunks)


async def test_http_error_falls_back(acls_context):
    ag = AntigravityProvider()
    ag.retrieve = AsyncMock(side_effect=httpx.HTTPError("connection refused"))

    retriever = HybridRetriever(antigravity=ag, emergency_cache=EmergencyCache())
    result = await retriever.retrieve(acls_context)

    assert result.source == "emergency_cache"
    assert result.degraded is True


async def test_no_coverage_raises_unavailable(uncovered_context):
    """Drug with no emergency_cache coverage — must raise, not fabricate."""
    ag = AntigravityProvider()
    ag.retrieve = AsyncMock(side_effect=httpx.TimeoutException("offline"))

    retriever = HybridRetriever(antigravity=ag, emergency_cache=EmergencyCache())

    with pytest.raises(RetrievalUnavailableError):
        await retriever.retrieve(uncovered_context)


async def test_antimicrobial_cache_fallback(antimicrobial_context):
    """Meropenem has emergency_cache coverage — degraded mode, not error."""
    ag = AntigravityProvider()
    ag.retrieve = AsyncMock(side_effect=httpx.TimeoutException("offline"))

    retriever = HybridRetriever(antigravity=ag, emergency_cache=EmergencyCache())
    result = await retriever.retrieve(antimicrobial_context)

    assert result.source == "emergency_cache"
    assert result.degraded is True
    assert any("meropenem" in c.excerpt_id for c in result.chunks)


async def test_empty_antigravity_response_falls_back(acls_context):
    """If Antigravity returns 0 chunks, fall back to emergency cache."""
    ag = AntigravityProvider()
    ag.retrieve = AsyncMock(return_value=[])

    retriever = HybridRetriever(antigravity=ag, emergency_cache=EmergencyCache())
    result = await retriever.retrieve(acls_context)

    assert result.source == "emergency_cache"
    assert result.degraded is True
