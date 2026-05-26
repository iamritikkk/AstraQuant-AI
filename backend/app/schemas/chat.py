"""Chat request/response models.

The shape is designed so a future streaming mode can emit the same fields
incrementally without renaming anything.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.canvas import CanvasPayload


ChatRole = Literal["user", "assistant", "system"]


class ChatTurn(BaseModel):
    role: ChatRole
    content: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    canvas_type: str | None = None
    tool_names: list[str] = Field(default_factory=list)


class ChatRequest(BaseModel):
    session_id: str
    message: str = Field(..., min_length=1, max_length=2000)


class ToolOutput(BaseModel):
    """Audit record of a single deterministic tool invocation."""

    tool: str
    ok: bool
    input: dict[str, Any] = Field(default_factory=dict)
    data: dict[str, Any] | None = None
    error: dict[str, Any] | None = None
    meta: dict[str, Any] = Field(default_factory=dict)


class ChatMeta(BaseModel):
    latency_ms: float
    model: str
    tool_calls: int
    intent: str | None = None


class ChatSessionState(BaseModel):
    turn_count: int
    portfolio_dirty: bool = False


class ChatResponse(BaseModel):
    session_id: str
    assistant_message: str
    canvas_payload: CanvasPayload | None = None
    tool_outputs: list[ToolOutput] = Field(default_factory=list)
    suggested_prompts: list[str] = Field(default_factory=list)
    session_state: ChatSessionState
    meta: ChatMeta
