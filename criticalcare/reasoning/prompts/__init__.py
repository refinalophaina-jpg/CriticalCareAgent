"""Prompt templates for the reasoning chain."""

from criticalcare.reasoning.prompts.extraction import (
    EXTRACTION_SYSTEM_PROMPT,
    build_extraction_user_message,
)
from criticalcare.reasoning.prompts.synthesis import (
    SYNTHESIS_SYSTEM_PROMPT,
    build_synthesis_user_message,
)

__all__ = [
    "EXTRACTION_SYSTEM_PROMPT",
    "SYNTHESIS_SYSTEM_PROMPT",
    "build_extraction_user_message",
    "build_synthesis_user_message",
]
