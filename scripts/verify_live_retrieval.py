"""End-to-end retrieval verification against a live mock Antigravity.

Skips Step 1/2 LLM calls (no API key in this env). Drives only the retrieval
half of the chain: HybridRetriever -> live mock Antigravity -> normalized
RetrievedChunks. Proves the HTTP contract, schema compatibility, and source
normalization all work against a real server.

Usage:
    python scripts/mock_antigravity.py &
    ANTIGRAVITY_URL=http://127.0.0.1:8080 python scripts/verify_live_retrieval.py
"""

from __future__ import annotations

import asyncio
import os
import sys

os.environ.setdefault("ANTIGRAVITY_URL", "http://127.0.0.1:8080")

from criticalcare.models.patient import PatientContext, RenalFunction
from criticalcare.retrieval.hybrid_retriever import HybridRetriever


async def main() -> int:
    ctx = PatientContext(
        age=68,
        sex="female",
        weight_actual_kg=71.0,
        renal=RenalFunction(scr_mgdl=1.9, on_crrt=True),
        drug_in_question="meropenem",
        diagnosis="Klebsiella pneumoniae VAP",
        setting="ICU",
    )

    retriever = HybridRetriever()

    print(f"Probing Antigravity at {os.environ['ANTIGRAVITY_URL']}...")
    available = await retriever.antigravity_available()
    print(f"  reachable: {available}")
    if not available:
        print("ERROR: Antigravity not reachable. Start mock with: python scripts/mock_antigravity.py")
        return 1

    print("\nRetrieving evidence for: meropenem / VAP / ICU on CRRT")
    result = await retriever.retrieve(ctx)

    print(f"\n  source:        {result.source}")
    print(f"  degraded:      {result.degraded}")
    print(f"  latency_ms:    {result.latency_ms:.1f}")
    print(f"  chunks:        {len(result.chunks)}")

    print("\nCitations (post-normalization):")
    for i, chunk in enumerate(result.chunks, 1):
        print(f"\n  [{i}] {chunk.source}")
        print(f"      excerpt_id:    {chunk.excerpt_id}")
        print(f"      evidence_type: {chunk.evidence_type}")
        print(f"      year:          {chunk.year}")
        print(f"      pmid:          {chunk.pmid}")
        print(f"      doi:           {chunk.doi}")

    print("\nChecks:")
    no_paths = all("/home/" not in c.source for c in result.chunks)
    no_degraded = not result.degraded
    pmids_backfilled = all(
        c.pmid is not None for c in result.chunks if "PubMed PMID:" in c.source
    )
    no_empty_strings = all(c.pmid != "" and c.doi != "" for c in result.chunks)

    print(f"  no file paths in sources:       {'PASS' if no_paths else 'FAIL'}")
    print(f"  not in degraded mode:           {'PASS' if no_degraded else 'FAIL'}")
    print(f"  PMIDs back-filled from paths:   {'PASS' if pmids_backfilled else 'FAIL'}")
    print(f"  empty pmid/doi coerced to None: {'PASS' if no_empty_strings else 'FAIL'}")

    return 0 if all([no_paths, no_degraded, pmids_backfilled, no_empty_strings]) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
