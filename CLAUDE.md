# CriticalCareAgent

Pharmacotherapy reasoning system for the acute care continuum (ED -> ICU).
Combines LLM-based clinical reasoning with deterministic PK math and
retrieval-augmented evidence from Antigravity.

## Setup

```bash
scripts/setup.sh        # or manually:
pip install -e ".[dev]"
cp .env.example .env    # fill in API keys
```

## Commands

```bash
make test               # run all tests
make lint               # ruff check
make typecheck          # mypy
make check              # lint + typecheck + test
make run-cli            # interactive REPL
make run-api            # FastAPI on :8000
make health             # probe LLM + Antigravity
make mock-ag            # start mock Antigravity on :8080
make verify-live        # exercise live retrieval against mock-ag (no LLM needed)
```

## Local development without live services

Two helpers in `scripts/` let you exercise the retrieval half without the
real Antigravity Optiplex or any LLM key:

- `scripts/mock_antigravity.py` — FastAPI stub on `:8080` with canned
  meropenem/vancomycin chunks (file-path sources, free-string
  evidence_types — same shape as the real server).
- `scripts/verify_live_retrieval.py` — drives `HybridRetriever` against
  the mock and reports the normalized chunks plus PASS/FAIL checks.

```bash
make mock-ag &          # start in background
make verify-live        # confirm end-to-end retrieval works
```

## Architecture

```
Query -> ExtractionStep (LLM) -> PatientContext
      -> asyncio.gather:
           PK Calculators (deterministic)
           HybridRetriever (Antigravity -> emergency cache fallback)
      -> SynthesisStep (LLM) -> ClinicalResponse
      -> SafetyFlagDetector (deterministic rules)
      -> Disclaimer + AuditLog
```

## Key Directories

| Path | Purpose |
|------|---------|
| `criticalcare/reasoning/` | Chain orchestrator, LLM steps, prompts |
| `criticalcare/retrieval/` | Antigravity client, hybrid retriever, emergency cache |
| `criticalcare/llm/` | Provider abstraction (Anthropic, OpenAI, Gemini) |
| `criticalcare/models/` | Pydantic schemas (PatientContext, ClinicalResponse, RetrievedChunk) |
| `criticalcare/safety/` | Deterministic safety flags, audit log, disclaimer |
| `criticalcare/api/` | FastAPI routes + middleware |
| `tests/` | pytest suite (asyncio_mode=auto) |
| `data/` | Runtime audit logs (gitignored except .gitkeep) |

## External Dependencies

- **Antigravity** at `$ANTIGRAVITY_URL` — evidence retrieval (POST /retrieve)
- **LLM provider** — set `$LLM_PROVIDER` (anthropic|openai|gemini) + API key

## Conventions

- Pydantic v2 models for all data contracts
- async/await throughout (httpx, LLM calls)
- Deterministic math (PK calculators, safety flags) never touches the LLM
- Tests use `respx` for HTTP mocking, `AsyncMock` for LLM calls
- No live services needed for tests
