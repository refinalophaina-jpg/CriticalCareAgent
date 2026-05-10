"""Patient context — the structured input to the reasoning chain.

PatientContext is populated in two stages:
1. LLM extraction (Step 1) fills the textual fields.
2. PK calculators (deterministic Python) fill the derived fields (CrCl, IBW, ABW,
   Child-Pugh score). Math never happens inside the LLM.
"""

from typing import Literal

from pydantic import BaseModel, Field


class RenalFunction(BaseModel):
    scr_mgdl: float | None = Field(None, description="Serum creatinine, mg/dL")
    crcl_mlmin: float | None = Field(
        None, description="Cockcroft-Gault CrCl, mL/min — computed by PK calculator"
    )
    on_crrt: bool = False
    on_ihd: bool = False
    aki_stage: Literal["1", "2", "3"] | None = None


class HepaticFunction(BaseModel):
    child_pugh_class: Literal["A", "B", "C"] | None = None
    child_pugh_score: int | None = Field(
        None, description="Computed score 5-15, derived from labs + ascites/encephalopathy"
    )
    tbili_mgdl: float | None = None
    albumin_gdl: float | None = None
    inr: float | None = None
    ast_ul: float | None = None
    alt_ul: float | None = None
    ascites: Literal["none", "mild", "moderate"] | None = None
    encephalopathy: Literal["none", "grade1-2", "grade3-4"] | None = None


class PatientContext(BaseModel):
    """Full structured representation of the patient and the question being asked."""

    age: int | None = None
    sex: Literal["male", "female"] | None = None

    weight_actual_kg: float | None = None
    weight_ibw_kg: float | None = Field(None, description="Devine — computed by PK calculator")
    weight_abw_kg: float | None = Field(None, description="Adjusted — computed by PK calculator")
    height_cm: float | None = None

    renal: RenalFunction = Field(default_factory=RenalFunction)
    hepatic: HepaticFunction = Field(default_factory=HepaticFunction)

    drug_in_question: str | None = None
    therapeutic_goal: str | None = None
    diagnosis: str | None = None
    comorbidities: list[str] = Field(default_factory=list)
    allergies: list[str] = Field(default_factory=list)
    current_medications: list[str] = Field(default_factory=list)

    setting: Literal["ED", "ICU", "ward", "unspecified"] = "unspecified"
    raw_query: str | None = Field(
        None, description="Original free-text query — kept for audit and prompt context"
    )

    def with_pk(self, updates: dict) -> "PatientContext":
        """Return a copy with computed PK values merged in. Used after PK calculator runs."""
        data = self.model_dump()
        if "crcl_mlmin" in updates:
            data["renal"]["crcl_mlmin"] = updates["crcl_mlmin"]
        if "weight_ibw_kg" in updates:
            data["weight_ibw_kg"] = updates["weight_ibw_kg"]
        if "weight_abw_kg" in updates:
            data["weight_abw_kg"] = updates["weight_abw_kg"]
        if "child_pugh_score" in updates:
            data["hepatic"]["child_pugh_score"] = updates["child_pugh_score"]
        if "child_pugh_class" in updates:
            data["hepatic"]["child_pugh_class"] = updates["child_pugh_class"]
        return PatientContext.model_validate(data)
