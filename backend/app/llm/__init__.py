"""LLM provider abstraction.

The agent layer talks to LLMs only through `BaseLLMProvider`. The factory
selects the concrete implementation at runtime based on `settings.llm_provider`.
Swapping providers is a config flip; no orchestration code changes.
"""

from app.llm.base import BaseLLMProvider, LLMResponse, LLMToolCall
from app.llm.factory import get_llm_provider

__all__ = ["BaseLLMProvider", "LLMResponse", "LLMToolCall", "get_llm_provider"]
