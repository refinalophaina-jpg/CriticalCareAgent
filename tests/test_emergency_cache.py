"""Emergency cache lookup tests. The cache is a small literal dict — tests
verify lookup heuristics and ensure the highest-acuity drugs are present."""

from criticalcare.retrieval.emergency_cache import EMERGENCY_DRUG_DATA, EmergencyCache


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
