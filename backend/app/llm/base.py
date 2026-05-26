"""Provider-neutral LLM interface.

`BaseLLMProvider` exposes the smallest surface the agent needs:
- `complete` for plain-text outputs (intent classifier, response synthesizer)
- `complete_with_tools` for OpenAI-compatible function-calling (the planner)

Concrete providers in `app/llm/groq.py` and `app/llm/openai.py` implement these
against their respective SDKs and translate native tool-call shapes into the
provider-neutral `LLMToolCall` dataclass.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, ClassVar, List, Optional


@dataclass(frozen=True)
class LLMToolCall:
    """One provider-neutral tool call requested by the LLM."""

    name: str
    arguments: dict
    call_id: Optional[str] = None


@dataclass(frozen=True)
class LLMResponse:
    """Provider-neutral chat completion result.

    `text` is the assistant's plain-text reply (None when only tool calls were
    returned). `tool_calls` is the parsed list of function-calling invocations
    the model wants to make. `model` is the actual model id that responded —
    surfaced in `ChatMeta.model` for observability.
    """

    text: Optional[str]
    tool_calls: List[LLMToolCall] = field(default_factory=list)
    model: str = ""


class BaseLLMProvider(ABC):
    """Abstract LLM provider used by the agent.

    Subclasses set `name` (canonical short id) and `default_model` (the model
    used when callers don't override). `complete*` methods must NEVER raise
    bare `Exception` past the boundary; wrap unexpected errors in
    `app.core.errors.LLMError` so the FastAPI handler can categorize them.
    """

    name: ClassVar[str] = "base"
    default_model: ClassVar[str] = ""

    @abstractmethod
    async def complete(
        self,
        *,
        system: str,
        user: str,
        model: Optional[str] = None,
        temperature: float = 0.0,
        max_tokens: int = 400,
    ) -> LLMResponse:
        """Single-shot chat completion. Returns text and the model id used."""

    @abstractmethod
    async def complete_with_tools(
        self,
        *,
        system: str,
        user: str,
        tools: List[dict[str, Any]],
        model: Optional[str] = None,
        temperature: float = 0.0,
    ) -> LLMResponse:
        """Chat completion with OpenAI-style `tools` array.

        Returns `LLMResponse` whose `tool_calls` reflect the model's plan.
        `text` may be populated if the model chose to respond directly instead
        of calling tools.
        """


__all__ = ["BaseLLMProvider", "LLMResponse", "LLMToolCall"]
