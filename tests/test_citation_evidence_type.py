"""Verify Citation.evidence_type accepts free strings from Antigravity.

The Citation model previously enforced a strict Literal enum, which rejected
novel evidence_type values that Antigravity returns (e.g., "PK_PD_study",
"clinical_guideline", "dosing_recommendation"). Now it's a free string.
"""

import pytest

from criticalcare.models.pharmacotherapy import Citation
from tests.conftest import make_response

ANTIGRAVITY_EVIDENCE_TYPES = [
    "clinical_guideline",
    "PK_PD_study",
    "dosing_recommendation",
    "reference_data",
    "consensus_statement",
    "cohort_study",
    "pharmacokinetic_analysis",
]

LEGACY_EVIDENCE_TYPES = [
    "meta_analysis",
    "systematic_review",
    "RCT",
    "PK_study",
    "observational",
    "guideline",
    "case_series",
    "package_insert",
    "expert_opinion",
    "emergency_cache",
]


class TestCitationFreeString:
    @pytest.mark.parametrize("etype", ANTIGRAVITY_EVIDENCE_TYPES)
    def test_novel_evidence_types_accepted(self, etype: str):
        citation = Citation(source="test", evidence_type=etype, excerpt_id="x:1")
        assert citation.evidence_type == etype

    @pytest.mark.parametrize("etype", LEGACY_EVIDENCE_TYPES)
    def test_legacy_evidence_types_still_work(self, etype: str):
        citation = Citation(source="test", evidence_type=etype, excerpt_id="x:1")
        assert citation.evidence_type == etype

    def test_clinical_response_validates_with_novel_type(self):
        resp = make_response(drug_name="meropenem")
        resp.citations = [
            Citation(
                source="PubMed PMID:38272210",
                evidence_type="PK_PD_study",
                excerpt_id="ag:vec:001",
                year=2023,
                pmid="38272210",
            )
        ]
        assert resp.citations[0].evidence_type == "PK_PD_study"

    def test_multiple_novel_types_in_one_response(self):
        resp = make_response(drug_name="vancomycin")
        resp.citations = [
            Citation(source="s1", evidence_type="clinical_guideline", excerpt_id="a"),
            Citation(source="s2", evidence_type="dosing_recommendation", excerpt_id="b"),
            Citation(source="s3", evidence_type="pharmacokinetic_analysis", excerpt_id="c"),
        ]
        types = [c.evidence_type for c in resp.citations]
        assert types == ["clinical_guideline", "dosing_recommendation", "pharmacokinetic_analysis"]
