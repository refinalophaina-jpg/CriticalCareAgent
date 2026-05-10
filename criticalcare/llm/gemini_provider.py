"""Google Gemini provider."""

import json
from typing import Any

import google.generativeai as genai

from criticalcare.llm.base import LLMProvider, LLMResponse


class GeminiProvider(LLMProvider):
    name = "gemini"

    def __init__(self, api_key: str, model: str = "gemini-1.5-pro"):
        genai.configure(api_key=api_key)
        self.model = model
        self._model = genai.GenerativeModel(model)

    async def complete(
        self,
        system_prompt: str,
        user_message: str,
        temperature: float = 0.1,
        max_tokens: int = 4096,
    ) -> LLMResponse:
        full = f"{system_prompt}\n\n---\n\n{user_message}"
        resp = await self._model.generate_content_async(
            full,
            generation_config={"temperature": temperature, "max_output_tokens": max_tokens},
        )
        return LLMResponse(text=resp.text or "", model=self.model)

    async def complete_structured(
        self,
        system_prompt: str,
        user_message: str,
        response_schema: dict[str, Any],
        schema_name: str,
        temperature: float = 0.0,
        max_tokens: int = 8192,
    ) -> dict[str, Any]:
        full = f"{system_prompt}\n\n---\n\n{user_message}"
        resp = await self._model.generate_content_async(
            full,
            generation_config={
                "temperature": temperature,
                "max_output_tokens": max_tokens,
                "response_mime_type": "application/json",
                "response_schema": response_schema,
            },
        )
        if not resp.text:
            raise RuntimeError(f"Gemini returned empty content for schema {schema_name}")
        return json.loads(resp.text)
