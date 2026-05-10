"""GET /schema — exposes ClinicalResponse JSON Schema for external consumers.

External AI agents and integrations can fetch this to validate / parse responses
without coupling to the Python source.
"""

from typing import Any

from fastapi import APIRouter

from criticalcare.models.pharmacotherapy import ClinicalResponse
from criticalcare.reasoning.prompts.synthesis import synthesis_schema

router = APIRouter()


@router.get("/schema")
async def get_schema() -> dict[str, Any]:
    return {
        "schema_version": ClinicalResponse.model_fields["response_schema_version"].default,
        "schema": synthesis_schema(ClinicalResponse.model_json_schema()),
    }


@router.get("/providers")
async def get_providers() -> dict[str, Any]:
    from criticalcare.config import settings

    return {
        "llm_provider": settings.llm_provider,
        "knowledge_sources": [
            {"name": "antigravity", "primary": True, "url": settings.antigravity_url},
            {"name": "emergency_cache", "primary": False, "purpose": "life-safety failover"},
        ],
    }
