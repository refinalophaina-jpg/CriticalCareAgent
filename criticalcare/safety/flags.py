"""Deterministic safety flag detector.

Rule-based scanner that runs over the parsed ClinicalResponse + PatientContext.
Cannot be reasoned away by the LLM and cannot be skipped. Runs in <10 ms.

Curated drug sets are intentionally conservative — false-positive flags are far
preferable to missed warnings in the ED/ICU. The LLM may also have raised flags
in its own output; this scanner adds (de-duplicating) on top.

Sources for drug-set membership: CredibleMeds (QTc), commonly accepted nephrotoxic
lists, Beers Criteria adjacency for NTI drugs.
"""

from typing import Literal

from criticalcare.models.pharmacotherapy import (
    ClinicalResponse,
    SafetyFlag,
    SafetyFlagType,
)

QTC_PROLONGING_DRUGS: set[str] = {
    "amiodarone", "sotalol", "dofetilide", "ibutilide", "procainamide", "quinidine",
    "azithromycin", "clarithromycin", "erythromycin", "moxifloxacin", "levofloxacin",
    "ciprofloxacin", "fluconazole", "voriconazole", "posaconazole",
    "haloperidol", "droperidol", "ziprasidone", "quetiapine", "olanzapine", "risperidone",
    "ondansetron", "granisetron",
    "methadone", "tramadol",
    "citalopram", "escitalopram",
    "donepezil",
    "hydroxychloroquine", "chloroquine",
}

NEPHROTOXIC_DRUGS: set[str] = {
    "vancomycin", "gentamicin", "tobramycin", "amikacin", "streptomycin",
    "colistin", "polymyxin",
    "amphotericin", "amphotericin b",
    "acyclovir", "ganciclovir", "foscarnet",
    "tenofovir",
    "ibuprofen", "ketorolac", "naproxen", "indomethacin",
    "iv contrast", "iodinated contrast",
    "cyclosporine", "tacrolimus",
    "cisplatin", "carboplatin", "methotrexate",
}

NARROW_THERAPEUTIC_INDEX: set[str] = {
    "warfarin", "digoxin", "phenytoin", "fosphenytoin", "carbamazepine",
    "lithium", "theophylline",
    "tacrolimus", "cyclosporine", "sirolimus",
    "vancomycin",
}

SEROTONERGIC_DRUGS: set[str] = {
    "fluoxetine", "sertraline", "paroxetine", "citalopram", "escitalopram",
    "venlafaxine", "duloxetine",
    "tramadol", "tapentadol",
    "linezolid", "methylene blue",
    "fentanyl", "meperidine",
    "ondansetron",
    "phenelzine", "selegiline", "rasagiline", "isocarboxazid",
}

ANTICOAG_BLEEDING_RISK: set[str] = {
    "warfarin", "heparin", "enoxaparin", "dalteparin", "fondaparinux",
    "rivaroxaban", "apixaban", "edoxaban", "dabigatran", "argatroban", "bivalirudin",
    "alteplase", "tenecteplase",
}


def _normalize(name: str) -> str:
    return name.lower().strip()


def _norm_set(drugs: list[str]) -> set[str]:
    return {_normalize(d) for d in drugs if d}


def _has_drug(needle: str, haystack: set[str]) -> bool:
    """Substring/prefix match — handles 'IV vancomycin' vs 'vancomycin', etc."""
    needle = _normalize(needle)
    if not needle:
        return False
    return any(d in needle or needle in d for d in haystack)


def _make(
    flag_type: SafetyFlagType,
    severity: Literal["critical", "warning", "advisory"],
    detail: str,
    action: str,
) -> SafetyFlag:
    return SafetyFlag(
        flag_type=flag_type,
        severity=severity,
        detail=detail,
        action_required=action,
        source="rule_engine",
    )


class SafetyFlagDetector:
    """Run after the LLM. Adds deterministic flags (de-duplicating on flag_type+detail)."""

    def scan(self, response: ClinicalResponse) -> ClinicalResponse:
        ctx = response.patient_context
        rec = response.drug_recommendation.name
        rec_norm = _normalize(rec)

        current_meds = _norm_set(ctx.current_medications)
        all_meds_for_check = current_meds | {rec_norm}

        new_flags: list[SafetyFlag] = []

        # 1. QTc prolongation — recommended drug + any current med both QTc-prolonging
        if _has_drug(rec_norm, QTC_PROLONGING_DRUGS):
            offenders = [
                m for m in current_meds if _has_drug(m, QTC_PROLONGING_DRUGS)
            ]
            if offenders:
                new_flags.append(
                    _make(
                        "QTc_prolongation",
                        "critical",
                        f"{rec} is QTc-prolonging and patient is also on: "
                        f"{', '.join(sorted(offenders))}.",
                        "Obtain baseline ECG; correct K+/Mg2+; consider alternative agent "
                        "or telemetry monitoring with serial ECGs.",
                    )
                )

        # 2. Nephrotoxicity — recommended nephrotoxic + AKI or CrCl < 30
        if _has_drug(rec_norm, NEPHROTOXIC_DRUGS):
            crcl = ctx.renal.crcl_mlmin
            aki = ctx.renal.aki_stage
            if (crcl is not None and crcl < 30) or aki is not None:
                new_flags.append(
                    _make(
                        "nephrotoxicity",
                        "critical",
                        f"{rec} is nephrotoxic; patient has "
                        + (f"CrCl {crcl} mL/min" if crcl is not None else f"AKI stage {aki}")
                        + ".",
                        "Reassess indication; consider non-nephrotoxic alternative or dose "
                        "reduction; monitor SCr/UOP daily; ensure adequate volume status.",
                    )
                )

        # 3. NTI advisory
        if _has_drug(rec_norm, NARROW_THERAPEUTIC_INDEX):
            new_flags.append(
                _make(
                    "narrow_therapeutic_index",
                    "advisory",
                    f"{rec} is a narrow-therapeutic-index drug.",
                    "Monitor levels per drug-specific TDM protocol; verify any "
                    "interacting medications.",
                )
            )

        # 4. Serotonin syndrome — recommended + current both serotonergic
        if _has_drug(rec_norm, SEROTONERGIC_DRUGS):
            others = [m for m in current_meds if _has_drug(m, SEROTONERGIC_DRUGS)]
            if others:
                new_flags.append(
                    _make(
                        "serotonin_syndrome",
                        "warning",
                        f"{rec} is serotonergic and patient is on: "
                        f"{', '.join(sorted(others))}.",
                        "Assess risk-benefit; if proceeding, monitor for "
                        "neuromuscular hyperactivity, autonomic instability, "
                        "altered mental status.",
                    )
                )

        # 5. HIT risk — heparin in current meds with implied prolonged use
        if any("heparin" in m for m in current_meds) and "heparin" in rec_norm:
            new_flags.append(
                _make(
                    "HIT_risk",
                    "advisory",
                    "Patient on heparin; reassess platelet count for HIT risk if "
                    "duration > 5 days or platelet drop >50% from baseline.",
                    "Order platelet count; calculate 4T score if drop suspected; "
                    "consider non-heparin anticoagulant (argatroban) if HIT confirmed.",
                )
            )

        # 6. Bleeding risk — multiple anticoagulants/antiplatelets concurrently
        anticoag_count = sum(
            1 for m in all_meds_for_check if _has_drug(m, ANTICOAG_BLEEDING_RISK)
        )
        if anticoag_count >= 2:
            new_flags.append(
                _make(
                    "bleeding_risk",
                    "warning",
                    f"Multiple anticoagulant/antithrombotic agents in regimen "
                    f"({anticoag_count}). Cumulative bleeding risk.",
                    "Confirm intentional combination (e.g., bridge); review duration; "
                    "monitor Hgb, signs of bleeding; verify renal function for DOACs.",
                )
            )

        # De-duplicate: skip if LLM already raised an identical (flag_type, detail) pair
        existing_keys = {(f.flag_type, f.detail) for f in response.safety_flags}
        for f in new_flags:
            if (f.flag_type, f.detail) not in existing_keys:
                response.safety_flags.append(f)

        return response
