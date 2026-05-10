"""Hardcoded life-safety fallback for ACLS / RSI / push-dose pressors / status.

When the Antigravity Optiplex is unreachable, the reasoning chain still needs to
produce safe answers for the highest-acuity scenarios. This module ships verified
doses inline so a network outage cannot block life-saving math.

Citations follow each entry — when chunks are returned to the synthesis prompt,
the LLM is anchored to these specific sources rather than parametric memory.

Sources: AHA ACLS 2020; standard ED RSI references; ACEP clinical policies.
"""

from criticalcare.models.retrieval import RetrievedChunk

EMERGENCY_DRUG_DATA: dict[str, dict[str, dict]] = {
    "acls": {
        "epinephrine": {
            "indication": "Cardiac arrest (VF/pVT, asystole, PEA)",
            "dose": "1 mg IV/IO push every 3-5 minutes",
            "route": "IV/IO",
            "caution": "Do not delay defibrillation in shockable rhythms",
            "source": "AHA ACLS 2020 Guidelines",
        },
        "amiodarone": {
            "indication": "Refractory VF/pVT after defibrillation + epinephrine",
            "dose": "300 mg IV/IO bolus; second dose 150 mg IV/IO if needed",
            "route": "IV/IO",
            "caution": "Hypotension; QTc prolongation",
            "source": "AHA ACLS 2020 Guidelines",
        },
        "lidocaine": {
            "indication": "Alternative to amiodarone in refractory VF/pVT",
            "dose": "1-1.5 mg/kg IV/IO; may repeat 0.5-0.75 mg/kg q5-10 min, max 3 mg/kg",
            "route": "IV/IO",
            "caution": "Reduce dose in hepatic impairment, elderly, CHF",
            "source": "AHA ACLS 2020 Guidelines",
        },
        "atropine": {
            "indication": "Symptomatic bradycardia",
            "dose": "1 mg IV every 3-5 min, max total 3 mg",
            "route": "IV",
            "caution": "Avoid in second-degree type II / third-degree AV block "
            "(may worsen) — pace instead",
            "source": "AHA ACLS 2020 Guidelines",
        },
        "adenosine": {
            "indication": "Stable narrow-complex SVT",
            "dose": "6 mg rapid IV push; if no conversion in 1-2 min, give 12 mg; "
            "may repeat 12 mg once",
            "route": "IV (large-bore, antecubital, with rapid saline flush)",
            "caution": "Brief asystole expected; warn patient. Avoid in "
            "WPW with atrial fibrillation",
            "source": "AHA ACLS 2020 Guidelines",
        },
        "calcium_chloride": {
            "indication": "Hyperkalemia, calcium channel blocker overdose, hypocalcemia",
            "dose": "1 g (10 mL of 10%) IV over 2-5 min via central line preferred",
            "route": "IV (central preferred — peripheral extravasation risk)",
            "caution": "Severe tissue necrosis if extravasates; use calcium gluconate "
            "peripherally (3 g = 1 g CaCl)",
            "source": "AHA ACLS 2020 Guidelines",
        },
    },
    "rsi": {
        "succinylcholine": {
            "indication": "RSI paralysis, depolarizing NMB",
            "dose": "1.5 mg/kg IV (use actual body weight); pediatric 2 mg/kg",
            "route": "IV",
            "caution": "Contraindicated: hyperkalemia, burns >24h old, "
            "denervation/crush >72h, malignant hyperthermia history",
            "source": "ACEP Clinical Policy on Procedural Sedation/RSI",
        },
        "rocuronium": {
            "indication": "RSI paralysis, non-depolarizing NMB; sux alternative",
            "dose": "1.2 mg/kg IV for RSI (high-dose); maintenance 0.6 mg/kg",
            "route": "IV",
            "caution": "Long duration ~45-60 min at RSI dose; "
            "ensure post-intubation sedation. Reverse with sugammadex if needed",
            "source": "ACEP Clinical Policy on Procedural Sedation/RSI",
        },
        "ketamine": {
            "indication": "RSI induction; dissociative; preferred in shock/sepsis/asthma",
            "dose": "1-2 mg/kg IV (use 1 mg/kg in shock to limit catecholamine surge)",
            "route": "IV",
            "caution": "Caution in elevated ICP without adequate sedation post-induction; "
            "emergence reactions; sympathomimetic — may unmask catecholamine depletion",
            "source": "ACEP Clinical Policy on Procedural Sedation/RSI",
        },
        "etomidate": {
            "indication": "RSI induction; hemodynamically neutral",
            "dose": "0.3 mg/kg IV",
            "route": "IV",
            "caution": "Adrenal suppression — use caution in sepsis/septic shock; "
            "myoclonus on induction",
            "source": "ACEP Clinical Policy on Procedural Sedation/RSI",
        },
        "propofol": {
            "indication": "RSI induction; rapid onset/offset",
            "dose": "1.5-2.5 mg/kg IV (reduce 25-50% in shock or elderly)",
            "route": "IV",
            "caution": "Hypotension — avoid in shock; egg/soy allergy precautions",
            "source": "ACEP Clinical Policy on Procedural Sedation/RSI",
        },
    },
    "push_dose_pressors": {
        "phenylephrine": {
            "indication": "Transient hypotension bridge to definitive therapy",
            "dose": "50-200 mcg IV every 1-5 minutes",
            "route": "IV (peripheral acceptable)",
            "caution": "Pure alpha — reflex bradycardia; avoid in severe LV dysfunction",
            "source": "EMCrit / standard ED practice",
            "preparation": "100 mcg/mL: 1 mL of 10 mg/100 mL phenylephrine bag = 100 mcg; "
            "or dilute 100 mcg of 10 mg/mL stock into 100 mL NS",
        },
        "epinephrine_push_dose": {
            "indication": "Profound hypotension bridge (peri-arrest, post-intubation)",
            "dose": "5-20 mcg IV every 1-5 minutes",
            "route": "IV",
            "caution": "Tachydysrhythmias; ischemia in CAD; not for prolonged use — "
            "transition to infusion",
            "source": "EMCrit / standard ED practice",
            "preparation": "10 mcg/mL: 1 mL of cardiac epi (1 mg/10 mL = 100 mcg/mL) "
            "diluted into 9 mL NS",
        },
    },
    "anaphylaxis_status": {
        "epinephrine_im_anaphylaxis": {
            "indication": "Anaphylaxis (first-line)",
            "dose": "0.3-0.5 mg IM (1:1000) anterolateral thigh; pediatric 0.01 mg/kg, max 0.3 mg",
            "route": "IM",
            "caution": "Repeat q5-15 min as needed; if refractory, start IV infusion",
            "source": "AAAAI/ACAAI Anaphylaxis Practice Parameter",
        },
        "lorazepam_status_epilepticus": {
            "indication": "Status epilepticus (first-line benzodiazepine)",
            "dose": "4 mg IV over 2 min; may repeat once after 5-10 min if seizure persists",
            "route": "IV",
            "caution": "Respiratory depression; if no IV access use IM midazolam 10 mg",
            "source": "Neurocritical Care Society / AES Status Epilepticus Guidelines",
        },
        "midazolam_im_status": {
            "indication": "Status epilepticus, no IV access",
            "dose": "10 mg IM (>40 kg); 5 mg IM (13-40 kg)",
            "route": "IM",
            "caution": "Respiratory depression; transition to IV when access obtained",
            "source": "RAMPART trial / AES Status Epilepticus Guidelines",
        },
    },
    "hyperkalemia": {
        "calcium_gluconate_hyperK": {
            "indication": "Hyperkalemia with ECG changes — membrane stabilization",
            "dose": "1-3 g IV over 2-5 min (3 g calcium gluconate = 1 g calcium chloride)",
            "route": "IV (peripheral OK for gluconate)",
            "caution": "Does NOT lower K — buys ~30-60 min while definitive therapy works",
            "source": "Standard hyperkalemia bundle",
        },
        "insulin_dextrose_hyperK": {
            "indication": "Hyperkalemia — intracellular K shift",
            "dose": "Regular insulin 10 units IV + D50 25 g IV (50 mL); "
            "monitor BG q1h x 4-6h",
            "route": "IV",
            "caution": "Hypoglycemia — common in CKD, lower BMI, BG <150; "
            "consider 5 units in these patients",
            "source": "Standard hyperkalemia bundle",
        },
    },
}


def _make_chunk(domain: str, drug_key: str, entry: dict) -> RetrievedChunk:
    text_parts = [
        f"Indication: {entry['indication']}",
        f"Dose: {entry['dose']}",
        f"Route: {entry['route']}",
        f"Caution: {entry['caution']}",
    ]
    if "preparation" in entry:
        text_parts.append(f"Preparation: {entry['preparation']}")
    text = " | ".join(text_parts)
    return RetrievedChunk(
        excerpt_id=f"emergency_cache:{domain}:{drug_key}",
        text=text,
        source=entry["source"],
        evidence_type="emergency_cache",
    )


class EmergencyCache:
    """Synchronous in-memory lookup. No network, no disk on the hot path."""

    def lookup(
        self, drug: str | None, domain_hint: str | None = None
    ) -> list[RetrievedChunk]:
        """Return matching chunks for a drug. Returns [] if no match.

        Lookup is fuzzy-ish: lowercase substring match against entry keys.
        """
        if not drug:
            return []
        needle = drug.lower().strip()
        matches: list[RetrievedChunk] = []

        domains = (
            [domain_hint] if domain_hint and domain_hint in EMERGENCY_DRUG_DATA
            else list(EMERGENCY_DRUG_DATA.keys())
        )

        for domain in domains:
            for drug_key, entry in EMERGENCY_DRUG_DATA[domain].items():
                if needle in drug_key.lower() or drug_key.lower().split("_")[0] in needle:
                    matches.append(_make_chunk(domain, drug_key, entry))

        return matches

    def has_coverage(self, drug: str | None) -> bool:
        return len(self.lookup(drug)) > 0
