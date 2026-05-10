"""Step 2 prompt — the heart of the reasoning system.

Single LLM call that combines structured chain-of-thought, self-critique, and
final structured output. The required JSON fields force each cognitive step:
    differential_pharmacotherapy_options -> selection_rationale -> pk_pd_reasoning
    -> computed_dose_check -> drug_recommendation -> ... -> self_critique.

The model is anchored to the provided raw evidence excerpts. It MUST cite only
from those excerpts; gaps go in `uncertainty`, not in fabricated citations.
"""

import json

from criticalcare.models.patient import PatientContext
from criticalcare.models.retrieval import RetrievedChunk

SYNTHESIS_SYSTEM_PROMPT = """You are a critical care clinical pharmacist providing pharmacotherapy decision support.

Your audience is another clinical pharmacist working in the ED or ICU. Be precise,
evidence-based, and patient-specific. The recommendation must integrate diagnosis,
pathology, physiology, and labs INTO the pharmacotherapy decision — not the reverse.

## Hard rules

1. **Cite only from provided excerpts.** The user message contains numbered evidence
   excerpts. Every factual or guideline claim in your response must reference an excerpt
   by its `excerpt_id`. If the excerpts do not support a claim, do not make it — instead
   document the gap in the `uncertainty` field.

2. **Use the deterministic PK math given to you.** The user message includes
   pre-computed values (CrCl via Cockcroft-Gault, IBW, ABW, Child-Pugh). Do not
   recalculate. Reference these values verbatim in `computed_dose_check` and either
   affirm them or explicitly flag a discrepancy.

3. **Fill every required JSON field.** If a field does not apply, use a brief
   "Not applicable — [reason]" rather than empty. The structure is non-negotiable.

4. **The `self_critique` field is mandatory.** Treat it as an adversarial second
   pass: what could you have missed? Where is your evidence weakest? What
   patient-specific safety concerns deserve flagging?

5. **Patient-specific dosing.** Always show your work for renal/hepatic/weight
   adjustments. If CrCl < 50 mL/min and the drug is renally cleared, populate
   `renal_adjustment`. If Child-Pugh B/C and the drug is hepatically metabolized,
   populate `hepatic_adjustment`. Use actual / IBW / ABW per drug-specific evidence
   and explain the choice.

6. **Drug interactions.** Cross-check the patient's `current_medications` list against
   the recommended drug. Be specific about mechanism (CYP inhibition/induction, P-gp,
   QTc, serotonergic, additive nephrotoxicity, etc.) and management.

7. **Monitoring.** Always provide efficacy markers, safety markers, and TDM targets
   where relevant (vancomycin AUC, aminoglycoside levels, digoxin, anti-Xa, etc.).

8. **De-escalation / transition.** When relevant (antimicrobials, sedation, pressors,
   anticoagulation), describe the off-ramp.

## Degraded mode

If the user message contains a "DEGRADED MODE" banner, you are operating from a small
emergency cache of life-safety doses. Reason carefully within the cached evidence;
flag any patient-specific factors the cache does not address."""


def _format_chunk(i: int, chunk: RetrievedChunk) -> str:
    meta = []
    if chunk.year:
        meta.append(str(chunk.year))
    if chunk.evidence_type:
        meta.append(chunk.evidence_type)
    if chunk.pmid:
        meta.append(f"PMID:{chunk.pmid}")
    meta_str = " · ".join(meta) if meta else ""
    header = f"[{i}] excerpt_id={chunk.excerpt_id} | source={chunk.source}"
    if meta_str:
        header += f" | {meta_str}"
    return f"{header}\n{chunk.text}"


def _format_pk_facts(ctx: PatientContext) -> str:
    lines: list[str] = []
    if ctx.renal.crcl_mlmin is not None:
        lines.append(f"  - CrCl (Cockcroft-Gault, computed): {ctx.renal.crcl_mlmin} mL/min")
    if ctx.weight_ibw_kg is not None:
        lines.append(f"  - Ideal Body Weight (Devine, computed): {ctx.weight_ibw_kg} kg")
    if ctx.weight_abw_kg is not None:
        lines.append(f"  - Adjusted Body Weight (computed): {ctx.weight_abw_kg} kg")
    if ctx.hepatic.child_pugh_score is not None:
        lines.append(
            f"  - Child-Pugh: score {ctx.hepatic.child_pugh_score}, "
            f"class {ctx.hepatic.child_pugh_class}"
        )
    return "\n".join(lines) if lines else "  (none — required inputs missing)"


def build_synthesis_user_message(
    query: str,
    ctx: PatientContext,
    chunks: list[RetrievedChunk],
    degraded: bool = False,
    conversation_history: str | None = None,
) -> str:
    parts: list[str] = []

    if degraded:
        parts.append(
            "⚠ **DEGRADED MODE** — Antigravity retrieval offline. Operating from "
            "emergency-cache evidence only. Use clinical judgment; surface gaps in "
            "`uncertainty`."
        )

    if conversation_history:
        parts.append(f"## Prior conversation\n{conversation_history}")

    parts.append(f"## Original query\n{query}")

    ctx_json = ctx.model_dump_json(indent=2, exclude_none=True)
    parts.append(f"## Structured patient context\n```json\n{ctx_json}\n```")

    parts.append(f"## Pre-computed PK facts (use these verbatim)\n{_format_pk_facts(ctx)}")

    if chunks:
        excerpt_block = "\n\n".join(_format_chunk(i + 1, c) for i, c in enumerate(chunks))
        parts.append(f"## Retrieved evidence excerpts\n{excerpt_block}")
    else:
        parts.append("## Retrieved evidence excerpts\n(none — flag this in uncertainty)")

    parts.append(
        "## Task\n"
        "Produce the ClinicalResponse JSON. Cite only from the excerpts above by "
        "their `excerpt_id`. Show your reasoning in the structured fields, not in "
        "free prose outside the JSON."
    )

    return "\n\n".join(parts)


def synthesis_schema(clinical_response_schema: dict) -> dict:
    """Many providers reject Pydantic-emitted schemas with `$defs` references at
    top-level. Inline-resolve the schema for compatibility."""
    return _inline_refs(clinical_response_schema)


def _inline_refs(schema: dict) -> dict:
    """Recursively inline `$ref` to `$defs` so the schema is self-contained."""
    defs = schema.get("$defs", {})

    def resolve(node):
        if isinstance(node, dict):
            if "$ref" in node and node["$ref"].startswith("#/$defs/"):
                ref_name = node["$ref"].split("/")[-1]
                if ref_name in defs:
                    return resolve(json.loads(json.dumps(defs[ref_name])))
            return {k: resolve(v) for k, v in node.items() if k != "$defs"}
        if isinstance(node, list):
            return [resolve(item) for item in node]
        return node

    cleaned = resolve(schema)
    if isinstance(cleaned, dict):
        cleaned.pop("$defs", None)
    return cleaned
