"""Hardcoded life-safety fallback for high-acuity clinical scenarios.

When the Antigravity Optiplex is unreachable, the reasoning chain still needs to
produce safe answers for the highest-acuity scenarios. This module ships verified
doses inline so a network outage cannot block life-saving math.

Citations follow each entry — when chunks are returned to the synthesis prompt,
the LLM is anchored to these specific sources rather than parametric memory.

Sources: AHA ACLS 2020; ACEP clinical policies; IDSA guidelines; CHEST 2021;
PADIS 2018; ASH HIT 2018; Sanford Guide 2025.
"""

from criticalcare.models.retrieval import RetrievedChunk

CACHE_VERSION = "2.0.0"
LAST_REVIEWED_DATE = "2026-05-24"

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
    "antimicrobial": {
        "meropenem": {
            "indication": "Empiric Gram-negative coverage (VAP, HAP, cIAI, febrile neutropenia)",
            "dose": "1-2 g IV q8h (standard infusion 30 min; extended infusion over 3h "
            "preferred for enhanced T>MIC). CRRT: 1 g IV q8-12h depending on effluent rate. "
            "CrCl <25 mL/min (non-CRRT): 0.5-1 g IV q12h",
            "route": "IV",
            "caution": "Seizure risk at high doses, especially with renal impairment. "
            "Cross-reactivity with penicillin allergy <1%. Lowers valproic acid levels "
            "significantly — avoid combination",
            "source": "IDSA HAP/VAP Guidelines 2016; Sanford Guide 2025",
        },
        "vancomycin": {
            "indication": "MRSA coverage (bacteremia, pneumonia, endocarditis, skin/soft tissue)",
            "dose": "Loading dose 25-30 mg/kg IV (actual body weight, max 3 g); "
            "maintenance: AUC-guided dosing target AUC/MIC 400-600 mg*h/L. "
            "Traditional trough-based: 15-20 mg/kg IV q8-12h",
            "route": "IV (infuse over 1-2h; rate <=1 g/h to avoid Red Man Syndrome)",
            "caution": "Nephrotoxic — monitor SCr daily; AUC-guided dosing preferred over "
            "trough-only. Concurrent nephrotoxins (pip-tazo, aminoglycosides) increase AKI risk. "
            "CRRT: 15-20 mg/kg IV q24-48h guided by levels",
            "source": "IDSA/ASHP/SIDP Vancomycin Guidelines 2020 (Rybak MJ et al.)",
        },
        "piperacillin_tazobactam": {
            "indication": "Empiric broad-spectrum coverage (HAP, cIAI, diabetic foot, "
            "febrile neutropenia)",
            "dose": "4.5 g IV q6h (extended infusion over 4h preferred for enhanced T>MIC). "
            "CrCl 20-40: 3.375 g IV q6h; CrCl <20: 2.25 g IV q6h; "
            "CRRT: 4.5 g IV q8h",
            "route": "IV",
            "caution": "AKI risk when combined with vancomycin (controversial but FDA-flagged). "
            "Sodium load ~9.4 mEq per 4.5 g dose — consider in fluid-restricted patients. "
            "Not active against ESBL producers",
            "source": "Sanford Guide 2025; IDSA cIAI Guidelines 2010 (updated 2017)",
        },
        "cefepime": {
            "indication": "Antipseudomonal cephalosporin (HAP/VAP, febrile neutropenia, cUTI)",
            "dose": "2 g IV q8h (extend infusion over 3h for MIC >=4). "
            "CrCl 30-60: 2 g q12h; CrCl 11-29: 1 g q12h; "
            "HD: 1 g after each session",
            "route": "IV",
            "caution": "Neurotoxicity (encephalopathy, seizures, myoclonus) especially in "
            "renal impairment — dose-reduce strictly. Not ESBL-stable",
            "source": "Sanford Guide 2025; FDA Safety Communication (cefepime neurotoxicity)",
        },
        "ceftriaxone": {
            "indication": "Community-acquired pneumonia, meningitis, GC infections, SBP prophylaxis",
            "dose": "1-2 g IV q24h; meningitis: 2 g IV q12h",
            "route": "IV/IM",
            "caution": "Do NOT mix with calcium-containing solutions (neonatal risk). "
            "Biliary sludging with prolonged use. No renal dose adjustment needed",
            "source": "IDSA CAP Guidelines 2019; Sanford Guide 2025",
        },
    },
    "anticoagulation": {
        "heparin_infusion": {
            "indication": "VTE treatment, ACS, PE, bridge to warfarin, DIC",
            "dose": "VTE: bolus 80 units/kg IV then 18 units/kg/h infusion. "
            "ACS: bolus 60 units/kg (max 4000 units) then 12 units/kg/h (max 1000 units/h). "
            "Titrate to aPTT 1.5-2.5x control per institutional nomogram",
            "route": "IV continuous infusion",
            "caution": "HIT risk after day 5 — monitor platelets q2-3 days. "
            "Reversal: protamine 1 mg per 100 units heparin given in last 2-3h",
            "source": "CHEST VTE Guidelines 2021",
        },
        "enoxaparin": {
            "indication": "VTE prophylaxis, VTE treatment, ACS (NSTEMI/UA)",
            "dose": "VTE prophylaxis: 40 mg SQ daily (30 mg daily if CrCl <30). "
            "VTE treatment: 1 mg/kg SQ q12h or 1.5 mg/kg SQ daily. "
            "CrCl <30: 1 mg/kg SQ daily (treatment dose)",
            "route": "SQ",
            "caution": "Accumulates in renal failure — monitor anti-Xa if CrCl <30. "
            "Avoid in severe obesity (>150 kg) without anti-Xa monitoring. "
            "Spinal/epidural hematoma risk with neuraxial procedures",
            "source": "CHEST VTE Guidelines 2021; enoxaparin prescribing information",
        },
        "argatroban": {
            "indication": "Anticoagulation in confirmed/suspected HIT",
            "dose": "Start 2 mcg/kg/min IV (no bolus); reduce to 0.5 mcg/kg/min in "
            "hepatic impairment. Target aPTT 1.5-3x baseline (max 100 sec)",
            "route": "IV continuous infusion",
            "caution": "Hepatically cleared — reduce dose in liver disease (Child-Pugh B/C). "
            "Artificially elevates INR — overlap with warfarin requires special "
            "transition protocol. Half-life ~45 min",
            "source": "ASH HIT Guidelines 2018; argatroban prescribing information",
        },
    },
    "sedation_analgesia": {
        "propofol_infusion": {
            "indication": "ICU sedation (mechanically ventilated patients)",
            "dose": "5-50 mcg/kg/min IV; start low and titrate to RASS target. "
            "Avoid >80 mcg/kg/min or >48h without triglyceride monitoring",
            "route": "IV continuous infusion",
            "caution": "Propofol-related infusion syndrome (PRIS) risk with prolonged/high-dose "
            "use: monitor triglycerides, CK, lactate q48h. Hypotension. "
            "Caloric contribution: 1.1 kcal/mL (lipid emulsion) — adjust nutrition",
            "source": "PADIS Guidelines 2018 (Devlin JW et al., Crit Care Med)",
        },
        "dexmedetomidine": {
            "indication": "ICU sedation (light-to-moderate); facilitate extubation; delirium",
            "dose": "0.2-1.5 mcg/kg/h IV; optional loading dose 0.5-1 mcg/kg over 10 min "
            "(omit in hemodynamically unstable patients)",
            "route": "IV continuous infusion",
            "caution": "Bradycardia and hypotension (especially with loading dose). "
            "Does not provide deep sedation alone — may need adjunct for procedures. "
            "No respiratory depression — advantage for extubation trials",
            "source": "PADIS Guidelines 2018; MENDS2 trial (Crit Care Med 2021)",
        },
        "fentanyl_infusion": {
            "indication": "ICU analgesia; procedural sedation adjunct; intubated patient pain",
            "dose": "25-200 mcg/h IV (0.5-3 mcg/kg/h); bolus 25-100 mcg IV for breakthrough. "
            "No renal dose adjustment (hepatic metabolism). Accumulates with prolonged use",
            "route": "IV continuous infusion",
            "caution": "Chest wall rigidity with rapid high-dose bolus (>5 mcg/kg). "
            "Serotonin syndrome risk with MAOIs/SSRIs. "
            "Tachyphylaxis — increasing requirements may signal uncontrolled pain source",
            "source": "PADIS Guidelines 2018; Barr J et al., Crit Care Med 2013",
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
