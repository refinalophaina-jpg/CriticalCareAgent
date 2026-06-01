"""Mock Antigravity server for local development.

Run with: python scripts/mock_antigravity.py
Then set ANTIGRAVITY_URL=http://localhost:8080 in .env.

Implements the same contract as the real Antigravity Optiplex:
  GET  /health     -> 200 OK
  POST /retrieve   -> {"chunks": [...]} (raw Pinecone-style excerpts)

Returns canned chunks per drug so the reasoning chain can be exercised
end-to-end without the real server. Includes file-path-style sources and
free-string evidence_types to mimic real-world responses.
"""

from __future__ import annotations

import uvicorn
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="Mock Antigravity", version="0.1.0")


class RetrieveRequest(BaseModel):
    drug: str
    indication: str | None = None
    domain: str | None = None
    top_k: int = 5
    raw_retrieval: bool = True


CANNED_CHUNKS: dict[str, list[dict]] = {
    "meropenem": [
        {
            "excerpt_id": "ag:vec:mero-001",
            "text": "Meropenem 1-2 g IV q8h with extended infusion over 3h achieves "
            "superior fT>MIC for Gram-negative bacilli with MIC 4-8 mcg/mL. "
            "CRRT dosing: 1 g IV q12h (effluent rate 25 mL/kg/h).",
            "source": "/home/olaiya/Antigravity/data/pubmed/38272210_abstract.txt",
            "evidence_type": "PK_PD_study",
            "year": 2024,
            "pmid": "",
            "doi": "",
            "relevance_score": 0.94,
        },
        {
            "excerpt_id": "ag:vec:mero-002",
            "text": "IDSA/ATS 2016 HAP/VAP guideline: empiric coverage for "
            "Pseudomonas aeruginosa includes meropenem 1 g IV q8h or "
            "piperacillin-tazobactam 4.5 g IV q6h. De-escalate based on culture.",
            "source": "IDSA 2016 HAP/VAP Guideline",
            "evidence_type": "clinical_guideline",
            "year": 2016,
            "pmid": "27418577",
            "doi": "10.1093/cid/ciw353",
            "relevance_score": 0.91,
        },
        {
            "excerpt_id": "ag:vec:mero-003",
            "text": "Meropenem dosing in CRRT: 1 g IV q8-12h depending on effluent "
            "rate; target fT>MIC >40%. Higher doses (2 g IV q8h) may be needed "
            "for organisms with MIC 8 mcg/mL.",
            "source": "/home/olaiya/Antigravity/data/pubmed/29550812_abstract.txt",
            "evidence_type": "dosing_recommendation",
            "year": 2018,
            "pmid": "",
            "doi": "",
            "relevance_score": 0.88,
        },
    ],
    "vancomycin": [
        {
            "excerpt_id": "ag:vec:vanc-001",
            "text": "Vancomycin AUC-guided dosing (target AUC/MIC 400-600 mg*h/L) "
            "is preferred over trough-only dosing in serious MRSA infections. "
            "Loading dose 25-30 mg/kg IV (ABW, max 3 g) recommended.",
            "source": "/home/olaiya/Antigravity/data/pubmed/32191793_abstract.txt",
            "evidence_type": "clinical_guideline",
            "year": 2020,
            "pmid": "",
            "doi": "",
            "relevance_score": 0.95,
        },
    ],
}


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/retrieve")
async def retrieve(req: RetrieveRequest) -> dict:
    drug_key = req.drug.lower().strip()
    for known_drug, chunks in CANNED_CHUNKS.items():
        if known_drug in drug_key or drug_key in known_drug:
            return {"chunks": chunks[: req.top_k]}
    return {"chunks": []}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8080)
