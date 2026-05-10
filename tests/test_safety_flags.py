"""Deterministic safety flag detector tests.

These flags must fire regardless of LLM output — that's the entire point of
having a rule-based backstop. Tests assert specific flag types are raised for
specific patient/drug combinations.
"""

from criticalcare.safety.flags import SafetyFlagDetector


def test_qtc_flag_fires_on_polypharmacy(make_clinical_response):
    """Patient on amio + fluconazole + ondansetron, recommended haldol -> critical QTc."""
    response = make_clinical_response(
        drug_name="haloperidol",
        current_meds=["amiodarone", "fluconazole", "ondansetron"],
    )
    out = SafetyFlagDetector().scan(response)
    assert any(
        f.flag_type == "QTc_prolongation" and f.severity == "critical"
        for f in out.safety_flags
    )


def test_nephrotoxicity_flag_fires_in_aki(make_clinical_response):
    """Vancomycin in AKI -> critical nephrotoxicity flag."""
    response = make_clinical_response(
        drug_name="vancomycin",
        current_meds=[],
        crcl=20.0,
        aki_stage="2",
    )
    out = SafetyFlagDetector().scan(response)
    assert any(
        f.flag_type == "nephrotoxicity" and f.severity == "critical"
        for f in out.safety_flags
    )


def test_no_nephrotoxicity_with_normal_renal(make_clinical_response):
    """Vancomycin with CrCl 90 -> no nephrotoxicity flag."""
    response = make_clinical_response(
        drug_name="vancomycin",
        current_meds=[],
        crcl=90.0,
    )
    out = SafetyFlagDetector().scan(response)
    assert not any(f.flag_type == "nephrotoxicity" for f in out.safety_flags)


def test_nti_advisory_for_warfarin(make_clinical_response):
    response = make_clinical_response(drug_name="warfarin")
    out = SafetyFlagDetector().scan(response)
    assert any(
        f.flag_type == "narrow_therapeutic_index" and f.severity == "advisory"
        for f in out.safety_flags
    )


def test_serotonin_combo(make_clinical_response):
    """Linezolid + SSRI -> serotonin syndrome warning."""
    response = make_clinical_response(
        drug_name="linezolid",
        current_meds=["sertraline"],
    )
    out = SafetyFlagDetector().scan(response)
    assert any(f.flag_type == "serotonin_syndrome" for f in out.safety_flags)


def test_bleeding_risk_multi_anticoag(make_clinical_response):
    response = make_clinical_response(
        drug_name="enoxaparin",
        current_meds=["warfarin"],
    )
    out = SafetyFlagDetector().scan(response)
    assert any(f.flag_type == "bleeding_risk" for f in out.safety_flags)


def test_no_false_positives_on_clean_case(make_clinical_response):
    response = make_clinical_response(
        drug_name="acetaminophen",
        current_meds=["pantoprazole"],
        crcl=80.0,
    )
    out = SafetyFlagDetector().scan(response)
    # Clean-ish case — should have no critical flags
    critical = [f for f in out.safety_flags if f.severity == "critical"]
    assert critical == []


def test_dedupes_with_existing_llm_flags(make_clinical_response):
    """If the LLM already raised a QTc flag with same detail, scanner shouldn't double."""
    response = make_clinical_response(
        drug_name="haloperidol",
        current_meds=["amiodarone"],
    )
    # Run twice — second pass should not duplicate
    detector = SafetyFlagDetector()
    response = detector.scan(response)
    initial_count = len(response.safety_flags)
    response = detector.scan(response)
    assert len(response.safety_flags) == initial_count
