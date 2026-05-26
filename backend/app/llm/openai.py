"""OpenAI implementation of `BaseLLMProvider`."""

from __future__ import annotations

import json
from typing import Any, ClassVar, List, Optional

from openai import AsyncOpenAI

from app.core.errors import LLMError
from app.core.logging import get_logger
from app.llm.base import BaseLLMProvider, LLMResponse, LLMToolCall

log = get_logger(__name__)


class OpenAIProvider(BaseLLMProvider):
    """Talks to api.openai.com using the official `openai` async SDK."""

    name: ClassVar[str] = "openai"
    default_model: ClassVar[str] = "gpt-4o-mini"

    def __init__(self, *, api_key: str, default_model: str | None = None, timeout_seconds: int = 30) -> None:
        if not api_key:
            raise LLMError("OPENAI_API_KEY is not set")
        self._client = AsyncOpenAI(api_key=api_key, timeout=timeout_seconds)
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
        except Exception as exc:  # noqa: BLE001 - wrap so callers can categorize
            log.exception("openai_complete_failed", extra={"err_message": str(exc)})
            raise LLMError("OpenAI complete failed", details={"error": str(exc)}) from exc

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
            log.exception("openai_tools_failed", extra={"err_message": str(exc)})
            raise LLMError("OpenAI tools call failed", details={"error": str(exc)}) from exc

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
