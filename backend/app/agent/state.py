"""AgentState shared across LangGraph nodes.

The state is a plain dict (LangGraph requires hashable + serializable). We
keep typed helpers around it so each node has a clear contract.
"""

from typing import Any, List, Literal, Optional, TypedDict

from app.schemas.canvas import CanvasPayload
from app.schemas.chat import ChatTurn
from app.schemas.portfolio import PortfolioSnapshot


IntentLabel = Literal[
    "risk_summary",
    "returns",
    "volatility",
    "sharpe",
    "drawdown",
    "var",
    "diversification",
    "correlation",
    "benchmark",
    "what_if",
    "holdings",
    "greet",
    "qa",
]


class PlannedToolCall(TypedDict):
    name: str
    arguments: dict
    call_id: Optional[str]


class ToolErrorRecord(TypedDict):
    tool: str
    code: str
    message: str


class AgentState(TypedDict, total=False):
    session_id: str
    user_message: str
    portfolio: PortfolioSnapshot
    chat_history: List[ChatTurn]
    intent: Optional[IntentLabel]
    planned_tool_calls: List[PlannedToolCall]
    tool_results: List[dict]
    canvas_payload: Optional[CanvasPayload]
    assistant_message: Optional[str]
    errors: List[ToolErrorRecord]
    model_name: str
