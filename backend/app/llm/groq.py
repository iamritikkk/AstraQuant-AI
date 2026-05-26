"""Groq implementation of `BaseLLMProvider`.

Groq's chat completions API is OpenAI-compatible (including tool calling on
Llama 3.1+, Llama 3.3, and Mixtral), so the request/response shape is
isomorphic to OpenAI's. We use the official `groq` Python SDK rather than
pointing the openai client at Groq's `base_url`, to keep typing crisp and
errors distinguishable in logs.
"""

from __future__ import annotations

import json
from typing import Any, ClassVar, List, Optional

from groq import AsyncGroq

from app.core.errors import LLMError
from app.core.logging import get_logger
from app.llm.base import BaseLLMProvider, LLMResponse, LLMToolCall

log = get_logger(__name__)


class GroqProvider(BaseLLMProvider):
    """Talks to api.groq.com using the official `groq` async SDK."""

    name: ClassVar[str] = "groq"
    default_model: ClassVar[str] = "llama-3.3-70b-versatile"

    def __init__(self, *, api_key: str, default_model: str | None = None, timeout_seconds: int = 30) -> None:
        if not api_key:
            raise LLMError("GROQ_API_KEY is not set")
        self._client = AsyncGroq(api_key=api_key, timeout=timeout_seconds)
        if default_model:
            self.default_model = default_model

    async def complete(
        self,
        *,
        system: str,
        user: str,
        model: Optional[str] = None,
        temperature: float = 0.0,
        max_tokens: int = 400,
    ) -> LLMResponse:
        chosen = model or self.default_model
        try:
            resp = await self._client.chat.completions.create(
                model=chosen,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                temperature=temperature,
                max_tokens=max_tokens,
            )
        except Exception as exc:  # noqa: BLE001
            log.exception("groq_complete_failed", extra={"err_message": str(exc)})
            raise LLMError("Groq complete failed", details={"error": str(exc)}) from exc

        text = (resp.choices[0].message.content or "").strip()
        return LLMResponse(text=text, tool_calls=[], model=chosen)

    async def complete_with_tools(
        self,
        *,
        system: str,
        user: str,
        tools: List[dict[str, Any]],
        model: Optional[str] = None,
        temperature: float = 0.0,
    ) -> LLMResponse:
        chosen = model or self.default_model
        try:
            resp = await self._client.chat.completions.create(
                model=chosen,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                tools=tools,
                tool_choice="auto",
                temperature=temperature,
            )
        except Exception as exc:  # noqa: BLE001
            log.exception("groq_tools_failed", extra={"err_message": str(exc)})
            raise LLMError("Groq tools call failed", details={"error": str(exc)}) from exc

        choice = resp.choices[0].message
        tool_calls: list[LLMToolCall] = []
        for tc in (choice.tool_calls or []):
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            tool_calls.append(LLMToolCall(name=tc.function.name, arguments=args, call_id=tc.id))

        text = (choice.content or "").strip() or None
        return LLMResponse(text=text, tool_calls=tool_calls, model=chosen)
