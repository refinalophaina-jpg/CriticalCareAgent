"""PK calculator unit tests. These are the deterministic ground truth — tests must
be exact rather than approximate, except where floating-point rounding requires."""

import pytest

from criticalcare.models.patient import HepaticFunction, PatientContext, RenalFunction
from criticalcare.utils.pk_calculators import (
    adjusted_body_weight,
    child_pugh_score,
    cockcroft_gault,
    compute_pk_facts,
    ideal_body_weight,
)


class TestCockcroftGault:
    def test_male_normal(self):
        # 65 yo male, 80 kg, SCr 1.0 -> ((140-65)*80*1.0)/(72*1.0) = 6000/72 = 83.33
        result = cockcroft_gault(65, 80, 1.0, "male")
        assert result == pytest.approx(83.33, abs=0.01)

    def test_female_factor(self):
        # Same patient as female -> 83.33 * 0.85 = 70.83
        result = cockcroft_gault(65, 80, 1.0, "female")
        assert result == pytest.approx(70.83, abs=0.01)

    def test_renal_impairment(self):
        # 75 yo female, 60 kg, SCr 2.5 -> ((140-75)*60*0.85)/(72*2.5)
        # = (65*60*0.85)/(180) = 3315/180 = 18.42
        result = cockcroft_gault(75, 60, 2.5, "female")
        assert result == pytest.approx(18.42, abs=0.01)

    def test_invalid_inputs(self):
        with pytest.raises(ValueError):
            cockcroft_gault(0, 80, 1.0, "male")
        with pytest.raises(ValueError):
            cockcroft_gault(65, 0, 1.0, "male")
        with pytest.raises(ValueError):
            cockcroft_gault(65, 80, 0, "male")


class TestIdealBodyWeight:
    def test_male_70_inches(self):
        # 70 in male: 50 + 2.3*(70-60) = 50 + 23 = 73 kg
        # 70 in = 177.8 cm
        assert ideal_body_weight(177.8, "male") == pytest.approx(73.0, abs=0.1)

    def test_female_64_inches(self):
        # 64 in female: 45.5 + 2.3*(64-60) = 45.5 + 9.2 = 54.7 kg
        # 64 in = 162.56 cm
        assert ideal_body_weight(162.56, "female") == pytest.approx(54.7, abs=0.1)

    def test_short_height_returns_base(self):
        # Below 60 inches returns base, no negative
        assert ideal_body_weight(150.0, "male") == 50.0
        assert ideal_body_weight(150.0, "female") == 45.5


class TestAdjustedBodyWeight:
    def test_obese(self):
        # actual=120, ibw=70: 120 > 1.3*70 = 91 -> ABW = 70 + 0.4*(120-70) = 90
        assert adjusted_body_weight(120, 70) == pytest.approx(90.0)

    def test_not_obese_returns_actual(self):
        # actual=80, ibw=70: 80 < 91 -> returns actual
        assert adjusted_body_weight(80, 70) == 80.0


class TestChildPugh:
    def test_class_a(self):
        # All best: tbili<2, alb>3.5, INR<1.7, no ascites, no enceph -> 5 (A)
        result = child_pugh_score(1.0, 4.0, 1.0, "none", "none")
        assert result is not None
        assert result == (5, "A")

    def test_class_b(self):
        # tbili 2.5 (2pt), alb 3.0 (2pt), INR 1.8 (2pt), mild ascites (2pt), grade1-2 (2pt) -> 10 (C)
        # Use lighter: tbili 2.5 (2), alb 3.0 (2), INR 1.0 (1), none (1), none (1) -> 7 (B)
        result = child_pugh_score(2.5, 3.0, 1.0, "none", "none")
        assert result is not None
        assert result == (7, "B")

    def test_class_c(self):
        # All worst: tbili>3, alb<2.8, INR>2.3, mod ascites, grade3-4 -> 15
        result = child_pugh_score(4.0, 2.0, 3.0, "moderate", "grade3-4")
        assert result is not None
        assert result == (15, "C")

    def test_missing_returns_none(self):
        assert child_pugh_score(None, 3.0, 1.0, "none", "none") is None
        assert child_pugh_score(2.0, 3.0, 1.0, None, "none") is None


class TestComputePkFacts:
    def test_full_picture(self):
        ctx = PatientContext(
            age=68,
            sex="female",
            weight_actual_kg=71.0,
            height_cm=165.0,
            renal=RenalFunction(scr_mgdl=1.9),
            hepatic=HepaticFunction(
                tbili_mgdl=1.0, albumin_gdl=3.8, inr=1.1,
                ascites="none", encephalopathy="none",
            ),
        )
        facts = compute_pk_facts(ctx)
        assert "crcl_mlmin" in facts
        # ((140-68) * 71 * 0.85) / (72 * 1.9) = 31.76
        assert facts["crcl_mlmin"] == pytest.approx(31.8, abs=0.5)
        assert "weight_ibw_kg" in facts
        assert "weight_abw_kg" in facts
        assert facts["child_pugh_score"] == 5
        assert facts["child_pugh_class"] == "A"

    def test_partial_inputs_skip_missing(self):
        ctx = PatientContext(
            age=68, sex="female", weight_actual_kg=71.0,
            renal=RenalFunction(scr_mgdl=1.9),
        )
        facts = compute_pk_facts(ctx)
        # CrCl computable, IBW not (no height), Child-Pugh not (no labs)
        assert "crcl_mlmin" in facts
        assert "weight_ibw_kg" not in facts
        assert "child_pugh_score" not in facts

    def test_with_pk_merges_correctly(self):
        ctx = PatientContext(age=68, sex="female", weight_actual_kg=71.0)
        ctx2 = ctx.with_pk({"crcl_mlmin": 25.5, "weight_ibw_kg": 56.7})
        assert ctx2.renal.crcl_mlmin == 25.5
        assert ctx2.weight_ibw_kg == 56.7
        # Original unchanged
        assert ctx.renal.crcl_mlmin is None
