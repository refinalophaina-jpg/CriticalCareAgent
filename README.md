# CriticalCareAgent

Pharmacotherapy reasoning system for the acute care continuum (ED → ICU). Built
for clinical pharmacists; integrates diagnosis, pathology, physiology, and labs
into the pharmacotherapy decision.

## Architecture

A reasoning engine that delegates retrieval to the Antigravity Optiplex (Pinecone +
PubMed/EuropePMC) and runs a fast, structured chain on top:

```
Query
  ↓
Step 1: LLM Extraction → PatientContext
  ↓
asyncio.gather(
  PK Calculators (Cockcroft-Gault, IBW, ABW, Child-Pugh),
  Antigravity raw_retrieval=True (or emergency_cache fallback)
)
  ↓
Step 2: Single Synthesis Call (forces CoT + self-critique + structured output)
  ↓
Deterministic SafetyFlagDetector (QTc / nephrotoxicity / NTI / serotonin / bleeding)
  ↓
ClinicalResponse (Pydantic, JSON-serializable)
```

Two LLM calls + one retrieval, parallelized — target latency ~5–7 s.

## Key principles

- **Antigravity is the sole knowledge source.** No local vector DB, no local PubMed.
- **No double synthesis.** Antigravity returns raw chunks via `raw_retrieval=True`.
- **PK math is deterministic Python.** LLMs don't do arithmetic on dosing.
- **Hard failover.** `emergency_cache.py` ships with verified ACLS/RSI/push-dose
  pressor doses for life-safety scenarios when Antigravity is offline.
- **Provider-agnostic LLM.** Anthropic / OpenAI / Gemini swappable via env var.
- **CLI + REST.** Typer CLI for pharmacist use, FastAPI for system-to-system
  integration. Both call the same chain.

## Install

```bash
pip install -e ".[dev]"
cp .env.example .env  # fill in API keys + ANTIGRAVITY_URL
```

## Usage

```bash
# CLI
criticalcare query "68F, 71kg, SCr 1.9, on CRRT. K. pneumoniae VAP. Dose meropenem?"
criticalcare interactive
criticalcare health

# REST
uvicorn criticalcare.api.app:app --host 0.0.0.0 --port 8000
curl -X POST localhost:8000/query \
  -H "X-API-Key: $API_KEY" \
  -d '{"query": "..."}'
curl localhost:8000/schema   # ClinicalResponse JSON schema for external consumers
```

## Test

```bash
python -m pytest tests/ -v
```

## Cross-repo coordination

The Antigravity API needs a `raw_retrieval=True` parameter on its `/retrieve`
endpoint that bypasses Antigravity's internal LLM and returns top-K Pinecone
excerpts verbatim.

## Disclaimer

Decision-support only. Verify dosing against current institutional protocols
and primary literature before acting. The treating clinician retains full
responsibility for the patient.
