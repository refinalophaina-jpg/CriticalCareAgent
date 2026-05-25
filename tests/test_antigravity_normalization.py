"""Verify the f944b9c Antigravity client fix: source normalization + evidence_type flexibility.

Simulates the actual Antigravity /retrieve JSON response for a meropenem query —
file-system paths as sources, empty-string pmid/doi, free-string evidence_type —
and confirms:
  1. RetrievedChunk parses without ValidationError (evidence_type is free string)
  2. _normalize_source converts paths to "PubMed PMID:..." labels
  3. pmid is back-filled from the filename when originally empty/missing
  4. Empty-string pmid/doi are coerced to None
  5. End-to-end through HybridRetriever: degraded=False, chunks have clean sources
"""

import pytest
import respx

from criticalcare.config import settings
from criticalcare.models.patient import PatientContext, RenalFunction
from criticalcare.models.retrieval import RetrievedChunk
from criticalcare.retrieval.antigravity import AntigravityProvider, _normalize_source
from criticalcare.retrieval.hybrid_retriever import HybridRetriever

ANTIGRAVITY_MEROPENEM_RESPONSE = {
    "chunks": [
        {
            "excerpt_id": "ag:vec:001",
            "text": "Meropenem 1-2g IV q8h extended infusion over 3h for serious "
            "Gram-negative infections including VAP. CRRT dose: 1g q12h.",
            "source": "/home/olaiya/Antigravity/data/pubmed/38272210_abstract.txt",
            "evidence_type": "clinical_guideline",
            "year": 2023,
            "pmid": "",
            "doi": "",
            "relevance_score": 0.94,
        },
        {
            "excerpt_id": "ag:vec:002",
            "text": "Extended infusion meropenem (3-hour infusion) achieves superior "
            "T>MIC compared with standard 30-min infusion, particularly for "
            "organisms with MIC 4-8 mcg/mL.",
            "source": "/home/olaiya/Antigravity/data/pubmed/31257842_abstract.txt",
            "evidence_type": "PK_PD_study",
            "year": 2019,
            "pmid": "",
            "doi": "10.1093/jac/dkz123",
            "relevance_score": 0.91,
        },
        {
            "excerpt_id": "ag:vec:003",
            "text": "CRRT dosing of meropenem: 1g IV q8-12h depending on effluent rate. "
            "Target fT>MIC >40% for bactericidal activity.",
            "source": "/home/olaiya/Antigravity/data/pubmed/29550812_abstract.txt",
            "evidence_type": "dosing_recommendation",
            "year": 2018,
            "pmid": None,
            "doi": None,
            "relevance_score": 0.88,
        },
        {
            "excerpt_id": "ag:vec:004",
            "text": "IDSA/ATS 2016 guideline recommends empiric antipseudomonal beta-lactam "
            "for HAP/VAP. Meropenem preferred when ESBL-producing organisms suspected.",
            "source": "IDSA 2016 HAP/VAP Guideline",
            "evidence_type": "guideline",
            "year": 2016,
            "pmid": "27418577",
            "doi": "10.1093/cid/ciw353",
            "relevance_score": 0.86,
        },
        {
            "excerpt_id": "ag:vec:005",
            "text": "Meropenem stability data for extended infusion.",
            "source": "/home/olaiya/Antigravity/data/misc/meropenem_stability.pdf",
            "evidence_type": "reference_data",
            "year": 2020,
            "pmid": "",
            "doi": "",
            "relevance_score": 0.72,
        },
    ]
}


class TestRetrievedChunkParsing:
    """evidence_type as free string + empty-string coercion."""

    def test_free_string_evidence_type_accepted(self):
        raw = ANTIGRAVITY_MEROPENEM_RESPONSE["chunks"][0]
        chunk = RetrievedChunk(**raw)
        assert chunk.evidence_type == "clinical_guideline"

    def test_novel_evidence_type_accepted(self):
        raw = ANTIGRAVITY_MEROPENEM_RESPONSE["chunks"][1]
        chunk = RetrievedChunk(**raw)
        assert chunk.evidence_type == "PK_PD_study"

    def test_empty_string_pmid_coerced_to_none(self):
        raw = ANTIGRAVITY_MEROPENEM_RESPONSE["chunks"][0]
        chunk = RetrievedChunk(**raw)
        assert chunk.pmid is None

    def test_empty_string_doi_coerced_to_none(self):
        raw = ANTIGRAVITY_MEROPENEM_RESPONSE["chunks"][0]
        chunk = RetrievedChunk(**raw)
        assert chunk.doi is None

    def test_real_pmid_preserved(self):
        raw = ANTIGRAVITY_MEROPENEM_RESPONSE["chunks"][3]
        chunk = RetrievedChunk(**raw)
        assert chunk.pmid == "27418577"

    def test_real_doi_preserved(self):
        raw = ANTIGRAVITY_MEROPENEM_RESPONSE["chunks"][1]
        chunk = RetrievedChunk(**raw)
        assert chunk.doi == "10.1093/jac/dkz123"


class TestNormalizeSource:
    """_normalize_source: file paths -> PMID labels, non-path sources untouched."""

    def test_pmid_path_becomes_label(self):
        chunk = RetrievedChunk(
            excerpt_id="x",
            text="text",
            source="/home/olaiya/Antigravity/data/pubmed/38272210_abstract.txt",
            evidence_type="guideline",
        )
        result = _normalize_source(chunk)
        assert result.source == "PubMed PMID:38272210"

    def test_pmid_backfilled_from_filename(self):
        chunk = RetrievedChunk(
            excerpt_id="x",
            text="text",
            source="/some/path/31257842_abstract.txt",
            evidence_type="study",
        )
        result = _normalize_source(chunk)
        assert result.pmid == "31257842"

    def test_existing_pmid_not_overwritten(self):
        chunk = RetrievedChunk(
            excerpt_id="x",
            text="text",
            source="/path/99999999_abstract.txt",
            evidence_type="study",
            pmid="12345678",
        )
        result = _normalize_source(chunk)
        assert result.source == "PubMed PMID:99999999"
        assert result.pmid == "12345678"

    def test_non_pmid_path_uses_stem(self):
        chunk = RetrievedChunk(
            excerpt_id="x",
            text="text",
            source="/home/olaiya/Antigravity/data/misc/meropenem_stability.pdf",
            evidence_type="ref",
        )
        result = _normalize_source(chunk)
        assert result.source == "meropenem_stability"
        assert result.pmid is None

    def test_clean_source_untouched(self):
        chunk = RetrievedChunk(
            excerpt_id="x",
            text="text",
            source="IDSA 2023 VAP Guideline",
            evidence_type="guideline",
        )
        result = _normalize_source(chunk)
        assert result.source == "IDSA 2023 VAP Guideline"

    def test_no_source_paths_in_any_normalized_chunk(self):
        for raw in ANTIGRAVITY_MEROPENEM_RESPONSE["chunks"]:
            chunk = _normalize_source(RetrievedChunk(**raw))
            assert "/home/" not in chunk.source, f"File path leaked: {chunk.source}"
            assert "\\" not in chunk.source, f"Backslash path leaked: {chunk.source}"

    def test_slash_in_guideline_name_not_treated_as_path(self):
        for name in ["HAP/VAP Guideline", "NSTEMI/UA Protocol", "ACS/STEMI 2024"]:
            chunk = RetrievedChunk(
                excerpt_id="x", text="text", source=name, evidence_type="guideline"
            )
            result = _normalize_source(chunk)
            assert result.source == name

    def test_url_not_treated_as_path(self):
        chunk = RetrievedChunk(
            excerpt_id="x",
            text="text",
            source="https://pubmed.ncbi.nlm.nih.gov/38272210",
            evidence_type="guideline",
        )
        result = _normalize_source(chunk)
        assert result.source == "https://pubmed.ncbi.nlm.nih.gov/38272210"

    def test_windows_path_normalized(self):
        chunk = RetrievedChunk(
            excerpt_id="x",
            text="text",
            source="C:\\Users\\data\\38272210_abstract.txt",
            evidence_type="study",
        )
        result = _normalize_source(chunk)
        assert result.source == "PubMed PMID:38272210"
        assert result.pmid == "38272210"


class TestAntigravityProviderEndToEnd:
    """Simulate the HTTP round-trip with respx and verify the full pipeline."""

    @pytest.fixture
    def meropenem_context(self) -> PatientContext:
        return PatientContext(
            drug_in_question="meropenem",
            diagnosis="VAP K. pneumoniae",
            renal=RenalFunction(on_crrt=True),
            setting="ICU",
        )

    async def test_provider_returns_normalized_chunks(self):
        provider = AntigravityProvider(url="http://test-ag:8080")
        async with respx.mock:
            respx.post("http://test-ag:8080/retrieve").respond(
                200, json=ANTIGRAVITY_MEROPENEM_RESPONSE
            )
            chunks = await provider.retrieve(
                drug="meropenem", indication="VAP", domain="antimicrobial", top_k=5
            )

        assert len(chunks) == 5
        for chunk in chunks:
            assert "/home/" not in chunk.source
            assert "\\" not in chunk.source
        assert chunks[0].source == "PubMed PMID:38272210"
        assert chunks[0].pmid == "38272210"
        assert chunks[0].doi is None

    async def test_provider_preserves_existing_pmid_and_doi(self):
        provider = AntigravityProvider(url="http://test-ag:8080")
        async with respx.mock:
            respx.post("http://test-ag:8080/retrieve").respond(
                200, json=ANTIGRAVITY_MEROPENEM_RESPONSE
            )
            chunks = await provider.retrieve(
                drug="meropenem", indication="VAP", domain="antimicrobial", top_k=5
            )

        idsa_chunk = chunks[3]
        assert idsa_chunk.source == "IDSA 2016 HAP/VAP Guideline"
        assert idsa_chunk.pmid == "27418577"
        assert idsa_chunk.doi == "10.1093/cid/ciw353"

    async def test_hybrid_retriever_not_degraded(self, meropenem_context):
        ag = AntigravityProvider(url="http://test-ag:8080")
        async with respx.mock:
            respx.post("http://test-ag:8080/retrieve").respond(
                200, json=ANTIGRAVITY_MEROPENEM_RESPONSE
            )
            retriever = HybridRetriever(antigravity=ag)
            result = await retriever.retrieve(meropenem_context)

        assert result.degraded is False
        assert result.source == "antigravity"
        assert len(result.chunks) == 5
        for chunk in result.chunks:
            assert "/home/" not in chunk.source

    async def test_timeout_raised_to_8s(self):
        assert settings.antigravity_timeout_sec == 8.0
        provider = AntigravityProvider()
        assert provider.timeout_sec == 8.0
