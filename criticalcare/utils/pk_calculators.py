"""Deterministic PK calculators.

Math never happens inside the LLM. The reasoning chain calls these functions on
the populated PatientContext and injects the computed values as facts into the
synthesis prompt. This eliminates a major source of clinical error (LLM
arithmetic mistakes that flip dosing decisions).

References:
- Cockcroft DW, Gault MH. Nephron 1976;16:31-41.
- Devine BJ. Drug Intell Clin Pharm 1974;8:650-5.
- Pugh RN et al. Br J Surg 1973;60:646-9.
"""

import contextlib
from typing import Literal

from criticalcare.models.patient import PatientContext


def cockcroft_gault(
    age: int,
    weight_kg: float,
    scr_mgdl: float,
    sex: Literal["male", "female"],
) -> float:
    """Estimated creatinine clearance in mL/min.

    Use actual body weight unless obese (>30% above IBW) — calling code is
    responsible for selecting the appropriate weight.
    """
    if scr_mgdl <= 0 or weight_kg <= 0 or age <= 0:
        raise ValueError("age, weight_kg, and scr_mgdl must be positive")
    factor = 1.0 if sex == "male" else 0.85
    return ((140 - age) * weight_kg * factor) / (72 * scr_mgdl)


def ideal_body_weight(height_cm: float, sex: Literal["male", "female"]) -> float:
    """Devine formula. Returns kg.

    For height < 60 inches, returns the base value (50 kg male, 45.5 kg female)
    — the formula gives non-physiological results below 60 inches.
    """
    height_inches = height_cm / 2.54
    base = 50.0 if sex == "male" else 45.5
    if height_inches <= 60:
        return base
    return base + 2.3 * (height_inches - 60)


def adjusted_body_weight(actual_kg: float, ibw_kg: float) -> float:
    """ABW for obese patients (actual > 130% IBW). Returns kg.

    For non-obese patients (actual <= 130% IBW), returns actual weight unchanged
    — many drugs use actual weight when not obese.
    """
    if actual_kg <= 1.3 * ibw_kg:
        return actual_kg
    return ibw_kg + 0.4 * (actual_kg - ibw_kg)


def child_pugh_score(
    tbili_mgdl: float | None,
    albumin_gdl: float | None,
    inr: float | None,
    ascites: Literal["none", "mild", "moderate"] | None,
    encephalopathy: Literal["none", "grade1-2", "grade3-4"] | None,
) -> tuple[int, Literal["A", "B", "C"]] | None:
    """Compute Child-Pugh score (5-15) and class A/B/C.

    Returns None if any required component is missing — partial scores are
    clinically misleading.
    """
    if any(v is None for v in (tbili_mgdl, albumin_gdl, inr, ascites, encephalopathy)):
        return None

    assert tbili_mgdl is not None and albumin_gdl is not None and inr is not None
    assert ascites is not None and encephalopathy is not None

    score = 0
    score += 1 if tbili_mgdl < 2 else 2 if tbili_mgdl <= 3 else 3
    score += 1 if albumin_gdl > 3.5 else 2 if albumin_gdl >= 2.8 else 3
    score += 1 if inr < 1.7 else 2 if inr <= 2.3 else 3
    score += {"none": 1, "mild": 2, "moderate": 3}[ascites]
    score += {"none": 1, "grade1-2": 2, "grade3-4": 3}[encephalopathy]

    cp_class: Literal["A", "B", "C"] = "A" if score <= 6 else "B" if score <= 9 else "C"
    return score, cp_class


def compute_pk_facts(ctx: PatientContext) -> dict:
    """Run all applicable PK calculators given a PatientContext. Returns the
    computed values as a dict suitable for `PatientContext.with_pk()`.

    Skips any calculation whose inputs are missing — the synthesis prompt will
    note the absent value rather than guess.
    """
    out: dict = {}

    if (
        ctx.age is not None
        and ctx.weight_actual_kg is not None
        and ctx.renal.scr_mgdl is not None
        and ctx.sex is not None
    ):
        with contextlib.suppress(ValueError):
            out["crcl_mlmin"] = round(
                cockcroft_gault(
                    age=ctx.age,
                    weight_kg=ctx.weight_actual_kg,
                    scr_mgdl=ctx.renal.scr_mgdl,
                    sex=ctx.sex,
                ),
                1,
            )

    if ctx.height_cm is not None and ctx.sex is not None:
        ibw = ideal_body_weight(ctx.height_cm, ctx.sex)
        out["weight_ibw_kg"] = round(ibw, 1)
        if ctx.weight_actual_kg is not None:
            out["weight_abw_kg"] = round(adjusted_body_weight(ctx.weight_actual_kg, ibw), 1)

    cp = child_pugh_score(
        tbili_mgdl=ctx.hepatic.tbili_mgdl,
        albumin_gdl=ctx.hepatic.albumin_gdl,
        inr=ctx.hepatic.inr,
        ascites=ctx.hepatic.ascites,
        encephalopathy=ctx.hepatic.encephalopathy,
    )
    if cp is not None:
        out["child_pugh_score"] = cp[0]
        out["child_pugh_class"] = cp[1]

    return out
