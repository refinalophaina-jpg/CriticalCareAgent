"""ClinicalResponse — the universal output contract.

Every consumer (CLI, FastAPI, external AI agents) receives this exact Pydantic
model serialized as JSON. The schema is versioned via response_schema_version.
"""

from typing import Literal

from pydantic import BaseModel, Field

from criticalcare.models.patient import PatientContext


class DrugRecommendation(BaseModel):
    name: str
    dose: str = Field(..., description="e.g. '4.5 g' or '15 mg/kg'")
    route: Literal["IV", "PO", "IM", "SQ", "IN", "TOP", "INH", "PR", "SL"]
    frequency: str = Field(..., description="e.g. 'q8h', 'continuous infusion'")
    duration: str | None = None
    infusion_details: str | None = Field(
        None, description="e.g. 'extended infusion over 4h'"
    )


class RenalDosing(BaseModel):
    crcl_threshold_mlmin: float | None = None
    adjusted_dose: str
    adjusted_frequency: str
    rationale: str
    source: str
    crrt_dose: str | None = None
    ihd_dose: str | None = None


class HepaticDosing(BaseModel):
    child_pugh_class: Literal["A", "B", "C"]
    adjusted_dose: str
    contraindicated: bool = False
    rationale: str


class TDMTarget(BaseModel):
    parameter: str = Field(..., description="e.g. 'AUC/MIC', 'trough', 'peak'")
    target_value: str = Field(..., description="e.g. '400-600 mg·h/L'")
    monitoring_frequency: str
    assay: str | None = None


class MonitoringPlan(BaseModel):
    efficacy_markers: list[str] = Field(default_factory=list)
    safety_markers: list[str] = Field(default_factory=list)
    tdm_targets: list[TDMTarget] = Field(default_factory=list)
    monitoring_interval: str | None = None


class DrugInteraction(BaseModel):
    perpetrator_drug: str
    severity: Literal["contraindicated", "major", "moderate", "minor"]
    mechanism: str
    clinical_effect: str
    management: str


SafetyFlagType = Literal[
    "QTc_prolongation",
    "nephrotoxicity",
    "hepatotoxicity",
    "serotonin_syndrome",
    "NMB_residual",
    "HIT_risk",
    "extravasation_risk",
    "REMS_drug",
    "narrow_therapeutic_index",
    "pregnancy_category_D_X",
    "anticholinergic_burden",
    "bleeding_risk",
]


class SafetyFlag(BaseModel):
    flag_type: SafetyFlagType
    severity: Literal["critical", "warning", "advisory"]
    detail: str
    action_required: str
    source: Literal["llm", "rule_engine"] = "rule_engine"


class EvidenceGrade(BaseModel):
    guideline_source: str = Field(..., description="e.g. 'IDSA 2023 VAP Guideline'")
    recommendation_grade: str = Field(
        ..., description="e.g. 'Strong, High Quality (A-I)' or 'GRADE 1B'"
    )
    grade_explanation: str


class Citation(BaseModel):
    source: str = Field(..., description="Excerpt source label from Antigravity")
    excerpt_id: str | None = Field(
        None, description="Antigravity Pinecone excerpt ID for traceability"
    )
    title: str | None = None
    authors: str | None = None
    journal: str | None = None
    year: int | None = None
    pmid: str | None = None
    doi: str | None = None
    evidence_type: Literal[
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


class SelfCritique(BaseModel):
    """Forced JSON field that makes the LLM critique its own output in the same call."""

    missed_interactions: str = Field(
        ..., description="Interactions you may have missed given this patient's medication list"
    )
    evidence_gaps: str = Field(
        ..., description="Where the cited evidence is weak, outdated, or absent"
    )
    safety_concerns_for_this_patient: str = Field(
        ..., description="Patient-specific safety concerns not yet flagged"
    )
    confidence: Literal["high", "medium", "low"]


class ClinicalResponse(BaseModel):
    """Universal output contract. Every consumer parses this exact schema."""

    response_schema_version: str = "0.1.0"
    degraded_mode: bool = Field(
        False, description="True if served from emergency_cache fallback"
    )

    query_summary: str = Field(..., description="Brief restatement of the question + patient")
    patient_context: PatientContext

    differential_pharmacotherapy_options: list[str] = Field(
        ..., description="Candidate agents considered before settling on the recommendation"
    )
    selection_rationale: str
    pk_pd_reasoning: str = Field(
        ..., description="Cite injected PK facts; reason about Vd, protein binding, time- vs conc-dependent"
    )
    computed_dose_check: str = Field(
        ..., description="Affirm or revise the deterministic PK math; show your work"
    )

    drug_recommendation: DrugRecommendation
    renal_adjustment: RenalDosing | None = None
    hepatic_adjustment: HepaticDosing | None = None
    monitoring: MonitoringPlan
    interactions: list[DrugInteraction] = Field(default_factory=list)
    alternative_agents: list[str] = Field(default_factory=list)
    evidence_grade: EvidenceGrade
    citations: list[Citation] = Field(default_factory=list)
    safety_flags: list[SafetyFlag] = Field(default_factory=list)
    de_escalation_plan: str | None = None
    uncertainty: str = Field(..., description="What you don't know or where evidence is thin")

    self_critique: SelfCritique

    disclaimer: str = ""
    raw_reasoning: str | None = Field(
        None, description="Optional full chain-of-thought for audit; not shown by default"
    )
    latency_ms: float | None = None
