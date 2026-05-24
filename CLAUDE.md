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
make typecheck          # mypy strict
make check              # lint + typecheck + test
make run-cli            # interactive REPL
make run-api            # FastAPI on :8000
make health             # probe LLM + Antigravity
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
