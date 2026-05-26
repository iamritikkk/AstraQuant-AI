"""ChatService: thin wrapper around the LangGraph agent.

Builds the AgentState and ToolContext from a session and returns a fully
populated `ChatResponse`. Routes don't talk to the agent directly; they call
this service.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from app.agent.graph import run_agent
from app.agent.state import AgentState
from app.core.config import get_settings
from app.core.logging import get_logger
from app.schemas.chat import (
    ChatMeta,
    ChatRequest,
    ChatResponse,
    ChatSessionState,
    ChatTurn,
    ToolOutput,
)
from app.services.market_data_service import get_market_data_service
from app.services.session_service import get_session_store
from app.tools.registry import ToolContext

log = get_logger(__name__)


def _load_sector_map() -> dict[str, str]:
    here = Path(__file__).resolve().parent.parent
    return json.loads((here / "data" / "sector_map.json").read_text())["sectors"]


_SECTOR_MAP: dict[str, str] | None = None


def _sector_map() -> dict[str, str]:
    global _SECTOR_MAP
    if _SECTOR_MAP is None:
        _SECTOR_MAP = _load_sector_map()
    return _SECTOR_MAP


class ChatService:
    async def handle(self, request: ChatRequest) -> ChatResponse:
        settings = get_settings()
        store = get_session_store()
        session = await store.get(request.session_id)

        ctx = ToolContext(
            portfolio=session.portfolio,
            market_data=get_market_data_service(),
            sector_map=_sector_map(),
        )

        state: AgentState = {
            "session_id": session.id,
            "user_message": request.message,
            "portfolio": session.portfolio,
            "chat_history": list(session.chat_history),
            "intent": None,
            "planned_tool_calls": [],
            "tool_results": [],
            "canvas_payload": None,
            "assistant_message": None,
            "errors": [],
            "model_name": _default_model_for(settings),
        }

        started = time.perf_counter()
        final_state = await run_agent(state, ctx)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 2)

        assistant_msg = (final_state.get("assistant_message") or "").strip()
        canvas_payload = final_state.get("canvas_payload")
        tool_results = final_state.get("tool_results", []) or []
        intent = final_state.get("intent")

        # Persist the turn.
        user_turn = ChatTurn(role="user", content=request.message)
        assistant_turn = ChatTurn(
            role="assistant",
            content=assistant_msg,
            canvas_type=(canvas_payload or {}).get("type") if isinstance(canvas_payload, dict) else None,
            tool_names=[r["tool"] for r in tool_results],
        )
        await store.append_turn(session.id, user_turn)
        session = await store.append_turn(session.id, assistant_turn)

        tool_outputs = [
            ToolOutput(
                tool=r["tool"],
                ok=r["ok"],
                input=r.get("input", {}),
                data=r.get("data"),
                error=r.get("error"),
                meta=r.get("meta", {}),
            )
            for r in tool_results
        ]

        return ChatResponse(
            session_id=session.id,
            assistant_message=assistant_msg
            or "I couldn't generate an answer for that request. Try a different question.",
            canvas_payload=canvas_payload,
            tool_outputs=tool_outputs,
            suggested_prompts=_suggested_prompts(intent),
            session_state=ChatSessionState(
                turn_count=len(session.chat_history),
                portfolio_dirty=False,
            ),
            meta=ChatMeta(
                latency_ms=latency_ms,
                model=final_state.get("model_name") or _default_model_for(settings),
                tool_calls=len(tool_outputs),
                intent=intent,
            ),
        )


def _default_model_for(settings) -> str:
    """Choose the surface-level model id when the agent state hasn't set one.

    Falls back to whichever provider is configured so observability stays
    accurate even before any LLM node runs (e.g. greet path).
    """
    provider = (getattr(settings, "llm_provider", "") or "").lower()
    if provider == "groq":
        return settings.groq_model
    return settings.openai_model


_BASE_PROMPTS = [
    "What is my portfolio risk vs Nifty 50?",
    "Show my sector diversification",
    "What is my maximum drawdown over the last year?",
    "Calculate the Sharpe ratio of my portfolio",
    "How correlated are my holdings?",
    "What happens if I reduce Reliance and add Gold ETF?",
]


def _suggested_prompts(intent: str | None) -> list[str]:
    by_intent = {
        "risk_summary": [
            "Compare these risk numbers against Nifty 50",
            "Which holdings contribute most to my volatility?",
            "What if I add 10% Gold ETF?",
        ],
        "benchmark": [
            "Show my drawdown history",
            "Where am I underperforming the index?",
            "What's my sector concentration vs the benchmark?",
        ],
        "diversification": [
            "Show pairwise correlations of my holdings",
            "Simulate adding 15% Gold ETF",
            "What is my single largest sector exposure?",
        ],
        "correlation": [
            "Which two holdings move together most?",
            "How would adding NIFTYBEES change correlation?",
        ],
        "what_if": [
            "Run another what-if reducing TCS by 5%",
            "Show the new sector pie",
        ],
    }
    if intent in by_intent:
        return by_intent[intent]
    return _BASE_PROMPTS[:3]


_chat_service: ChatService | None = None


def get_chat_service() -> ChatService:
    global _chat_service
    if _chat_service is None:
        _chat_service = ChatService()
    return _chat_service
