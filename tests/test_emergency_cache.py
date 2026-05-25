"""Emergency cache lookup tests. The cache is a small literal dict — tests
verify lookup heuristics and ensure the highest-acuity drugs are present."""

from datetime import date, timedelta

from criticalcare.retrieval.emergency_cache import (
    CACHE_VERSION,
    EMERGENCY_DRUG_DATA,
    LAST_REVIEWED_DATE,
    EmergencyCache,
)


def test_acls_drugs_present():
    """Every ACLS drug listed in the plan must be in the cache."""
    expected = {"epinephrine", "amiodarone", "lidocaine", "atropine", "adenosine"}
    actual = set(EMERGENCY_DRUG_DATA["acls"].keys())
    assert expected.issubset(actual)


def test_rsi_drugs_present():
    expected = {"succinylcholine", "rocuronium", "ketamine", "etomidate", "propofol"}
    actual = set(EMERGENCY_DRUG_DATA["rsi"].keys())
    assert expected.issubset(actual)


def test_lookup_finds_epinephrine():
    cache = EmergencyCache()
    chunks = cache.lookup("epinephrine")
    assert len(chunks) >= 1
    assert any("1 mg" in c.text for c in chunks)


def test_lookup_returns_evidence_type_emergency_cache():
    cache = EmergencyCache()
    chunks = cache.lookup("ketamine")
    assert all(c.evidence_type == "emergency_cache" for c in chunks)


def test_lookup_with_domain_hint_narrows():
    cache = EmergencyCache()
    chunks_acls = cache.lookup("epinephrine", domain_hint="acls")
    chunks_anaphylaxis = cache.lookup("epinephrine", domain_hint="anaphylaxis_status")
    # ACLS hint -> 1 mg IV cardiac arrest entry; anaphylaxis hint -> IM entry
    assert any("1 mg IV" in c.text for c in chunks_acls)
    assert any("0.3-0.5 mg IM" in c.text or "IM" in c.text for c in chunks_anaphylaxis)


def test_lookup_returns_empty_for_unknown():
    cache = EmergencyCache()
    assert cache.lookup("zyzzyx-fake-drug") == []


def test_lookup_handles_none():
    assert EmergencyCache().lookup(None) == []


def test_has_coverage():
    cache = EmergencyCache()
    assert cache.has_coverage("epinephrine") is True
    assert cache.has_coverage("zyzzyx") is False


def test_antimicrobial_drugs_present():
    expected = {"meropenem", "vancomycin", "piperacillin_tazobactam", "cefepime", "ceftriaxone"}
    actual = set(EMERGENCY_DRUG_DATA["antimicrobial"].keys())
    assert expected.issubset(actual)


def test_anticoagulation_drugs_present():
    expected = {"heparin_infusion", "enoxaparin", "argatroban"}
    actual = set(EMERGENCY_DRUG_DATA["anticoagulation"].keys())
    assert expected.issubset(actual)


def test_sedation_drugs_present():
    expected = {"propofol_infusion", "dexmedetomidine", "fentanyl_infusion"}
    actual = set(EMERGENCY_DRUG_DATA["sedation_analgesia"].keys())
    assert expected.issubset(actual)


def test_cache_version_metadata():
    assert CACHE_VERSION
    assert LAST_REVIEWED_DATE


def test_cache_freshness():
    """Intentional time-bomb: fails if cache not reviewed within 24 months."""
    reviewed = date.fromisoformat(LAST_REVIEWED_DATE)
    max_age = timedelta(days=730)
    assert date.today() - reviewed <= max_age, (
        f"Emergency cache review overdue. LAST_REVIEWED_DATE={LAST_REVIEWED_DATE} "
        f"is older than 24 months. Review all entries against current guidelines."
    )


def test_all_entries_have_source():
    for domain, drugs in EMERGENCY_DRUG_DATA.items():
        for drug_key, entry in drugs.items():
            assert "source" in entry and entry["source"], (
                f"{domain}/{drug_key} missing source"
            )
