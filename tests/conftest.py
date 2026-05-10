"""Shared test fixtures."""

import pytest

from criticalcare.models.patient import HepaticFunction, PatientContext, RenalFunction
from criticalcare.models.pharmacotherapy import (
    Citation,
    ClinicalResponse,
    DrugRecommendation,
    EvidenceGrade,
    MonitoringPlan,
    SelfCritique,
)


@pytest.fixture
def sample_patient_context() -> PatientContext:
    return PatientContext(
        age=68,
        sex="female",
        weight_actual_kg=71.0,
        height_cm=165.0,
        renal=RenalFunction(scr_mgdl=1.9, on_crrt=True),
        hepatic=HepaticFunction(),
        drug_in_question="meropenem",
        diagnosis="Klebsiella pneumoniae VAP",
        comorbidities=["AKI on CRRT", "type 2 diabetes"],
        allergies=[],
        current_medications=["norepinephrine infusion", "propofol", "fentanyl"],
        setting="ICU",
        raw_query="68F, 71kg, SCr 1.9, on CRRT. K. pneumoniae VAP. Dose meropenem?",
    )


def make_response(
    drug_name: str = "meropenem",
    dose: str = "1 g",
    current_meds: list[str] | None = None,
    crcl: float | None = None,
    aki_stage: str | None = None,
) -> ClinicalResponse:
    """Build a minimal valid ClinicalResponse for safety-flag tests."""
    ctx = PatientContext(
        age=65,
        sex="male",
        weight_actual_kg=80.0,
        renal=RenalFunction(crcl_mlmin=crcl, aki_stage=aki_stage),  # type: ignore[arg-type]
        hepatic=HepaticFunction(),
        drug_in_question=drug_name,
        diagnosis="test",
        current_medications=current_meds or [],
    )
    return ClinicalResponse(
        query_summary="test",
        patient_context=ctx,
        differential_pharmacotherapy_options=[drug_name],
        selection_rationale="test",
        pk_pd_reasoning="test",
        computed_dose_check="test",
        drug_recommendation=DrugRecommendation(
            name=drug_name, dose=dose, route="IV", frequency="q8h"
        ),
        monitoring=MonitoringPlan(),
        evidence_grade=EvidenceGrade(
            guideline_source="test", recommendation_grade="A-I", grade_explanation="test"
        ),
        citations=[
            Citation(source="test", evidence_type="guideline", excerpt_id="test:1")
        ],
        uncertainty="test",
        self_critique=SelfCritique(
            missed_interactions="none",
            evidence_gaps="none",
            safety_concerns_for_this_patient="none",
            confidence="high",
        ),
    )


@pytest.fixture
def make_clinical_response():
    return make_response
