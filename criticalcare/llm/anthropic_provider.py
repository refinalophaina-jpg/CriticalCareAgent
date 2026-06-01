"""Anthropic Claude provider — primary backbone."""

import json
from typing import Any

from anthropic import AsyncAnthropic

from criticalcare.llm.base import LLMProvider, LLMResponse


class AnthropicProvider(LLMProvider):
    name = "anthropic"

    def __init__(self, api_key: str, model: str = "claude-sonnet-4-6"):
        self.client = AsyncAnthropic(api_key=api_key)
        self.model = model

    async def complete(
        self,
        system_prompt: str,
        user_message: str,
        temperature: float = 0.1,
        max_tokens: int = 4096,
    ) -> LLMResponse:
        msg = await self.client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            temperature=temperature,
            system=system_prompt,
            messages=[{"role": "user", "content": user_message}],
        )
        text = "".join(b.text for b in msg.content if b.type == "text")
        return LLMResponse(
            text=text,
            model=self.model,
            input_tokens=msg.usage.input_tokens,
            output_tokens=msg.usage.output_tokens,
        )

    async def complete_structured(
        self,
        system_prompt: str,
        user_message: str,
        response_schema: dict[str, Any],
        schema_name: str,
        temperature: float = 0.0,
        max_tokens: int = 8192,
    ) -> dict[str, Any]:
        msg = await self.client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            temperature=temperature,
            system=system_prompt,
            messages=[{"role": "user", "content": user_message}],
            tools=[
                {
                    "name": schema_name,
                    "description": f"Structured output conforming to the {schema_name} schema",
                    "input_schema": response_schema,
                }
            ],
            tool_choice={"type": "tool", "name": schema_name},
        )
        for block in msg.content:
            if block.type == "tool_use" and block.name == schema_name:
                return dict(block.input) if isinstance(block.input, dict) else json.loads(
                    json.dumps(block.input)
                )
        raise RuntimeError(f"Anthropic did not return tool_use for schema {schema_name}")
