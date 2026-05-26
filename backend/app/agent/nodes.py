"""LangGraph node implementations.

Each node accepts the AgentState dict and returns a partial dict of updates.
The graph wiring lives in `graph.py`.

The intent_classifier + tool_planner + response_synthesizer are LLM-driven.
They talk only to `BaseLLMProvider`; the concrete provider (Groq/OpenAI) is
chosen by `app.llm.factory.get_llm_provider()`. `tool_executor` and
`canvas_resolver` are pure Python and cannot drift.
"""

from __future__ import annotations

import json
import uuid
from typing import Any, List

from app.agent.intent_router import resolve_canvas
from app.agent.prompts import (
    INTENT_CLASSIFIER_SYSTEM,
    PLANNER_SYSTEM,
    SYNTHESIZER_SYSTEM,
)
from app.agent.state import AgentState, PlannedToolCall
from app.core.errors import LLMError
from app.core.logging import get_logger
from app.llm import get_llm_provider
from app.schemas.chat import ChatTurn
from app.schemas.portfolio import PortfolioSnapshot
from app.tools.registry import ToolContext, dispatch, openai_function_schemas

log = get_logger(__name__)


_VALID_INTENTS = {
    "risk_summary", "returns", "volatility", "sharpe", "drawdown", "var",
    "diversification", "correlation", "benchmark", "what_if", "holdings",
    "greet", "qa",
}


def _portfolio_summary(p: PortfolioSnapshot) -> str:
    parts = [f"{h.symbol} ({h.sector or 'Unknown'}): {h.weight*100:.1f}%" for h in p.holdings[:20]]
    extra = "" if len(p.holdings) <= 20 else f" +{len(p.holdings)-20} more"
    return "Portfolio holdings: " + ", ".join(parts) + extra


def _history_block(history: List[ChatTurn] | None, max_turns: int = 6) -> str:
    """Format the last `max_turns` chat turns for inclusion in an LLM user payload.

    Returns an empty string when there is no prior history so first-turn prompts
    stay identical to the original wording (and existing route tests stay green).
    The cap keeps token cost bounded; 6 turns covers ~3 user/assistant exchanges.
    """
    if not history:
        return ""
    recent = history[-max_turns:]
    lines = [f"{t.role.upper()}: {t.content.strip()}" for t in recent if t.content]
    if not lines:
        return ""
    return "Recent conversation:\n" + "\n".join(lines) + "\n\n"


# --- intent_classifier ----------------------------------------------------


async def intent_classifier_node(state: AgentState) -> dict[str, Any]:
    msg = state.get("user_message", "").strip()
    portfolio = state["portfolio"]
    history = state.get("chat_history") or []

    # Rule-based first pass for cheap intents.
    lower = msg.lower()
    if not lower:
        return {"intent": "greet"}
    if any(g in lower for g in ["hello", "hi ", "thanks", "thank you", "good morning"]):
        if len(lower) < 30:
            return {"intent": "greet"}

    provider = get_llm_provider()
    user_payload = (
        f"{_history_block(history)}"
        f"{_portfolio_summary(portfolio)}\n\n"
        f"User message: {msg}"
    )
    try:
        resp = await provider.complete(
            system=INTENT_CLASSIFIER_SYSTEM,
            user=user_payload,
            temperature=0.0,
            max_tokens=20,
        )
        label = (resp.text or "qa").strip().lower().split()[0] if resp.text else "qa"
        model_used = resp.model
    except Exception as exc:  # noqa: BLE001
        log.warning("intent_llm_failed", extra={"err_message": str(exc)})
        label = "qa"
        model_used = provider.default_model

    if label not in _VALID_INTENTS:
        label = "qa"
    log.info("intent_classified", extra={"intent": label})
    return {"intent": label, "model_name": model_used}


# --- tool_planner ---------------------------------------------------------


async def tool_planner_node(state: AgentState) -> dict[str, Any]:
    intent = state.get("intent")
    # Short-circuit intents that don't need a computation. Holdings are already
    # present in the portfolio snapshot — the canvas resolver renders them
    # directly. Running the planner LLM would just produce noise.
    if intent in {"greet", "holdings"}:
        return {"planned_tool_calls": []}

    provider = get_llm_provider()
    tools_schema = openai_function_schemas()
    history = state.get("chat_history") or []

    user_blob = (
        f"{_history_block(history)}"
        f"Intent: {intent}\n"
        f"{_portfolio_summary(state['portfolio'])}\n\n"
        f"User message: {state['user_message']}\n\n"
        "Choose the tools to invoke. If no tool is needed, respond with plain text."
    )

    try:
        resp = await provider.complete_with_tools(
            system=PLANNER_SYSTEM,
            user=user_blob,
            tools=tools_schema,
            temperature=0.0,
        )
    except LLMError:
        raise
    except Exception as exc:  # noqa: BLE001
        log.exception("planner_llm_failed", extra={"err_message": str(exc)})
        raise LLMError("Tool planner LLM call failed", details={"error": str(exc)}) from exc

    planned: list[PlannedToolCall] = []
    for tc in resp.tool_calls:
        planned.append(
            PlannedToolCall(
                name=tc.name,
                arguments=tc.arguments or {},
                call_id=tc.call_id or uuid.uuid4().hex,
            )
        )

    # Heuristic fallbacks for intents the planner sometimes under-resolves.
    intent_to_tool = {
        "volatility": ("calculate_volatility", {"lookback_days": 365}),
        "returns": ("calculate_returns", {"lookback_days": 365, "frequency": "daily"}),
        "sharpe": ("calculate_sharpe_ratio", {"lookback_days": 365}),
        "drawdown": ("calculate_max_drawdown", {"lookback_days": 365}),
        "var": ("calculate_var", {"lookback_days": 365, "confidence": 0.95}),
        "diversification": ("calculate_sector_exposure", {}),
        "correlation": ("calculate_correlation_matrix", {"lookback_days": 365}),
        "benchmark": ("benchmark_comparison", {"lookback_days": 365}),
        "risk_summary": None,  # handled below
    }
    _RISK_BATTERY = [
        ("calculate_volatility", {"lookback_days": 365}),
        ("calculate_sharpe_ratio", {"lookback_days": 365}),
        ("calculate_max_drawdown", {"lookback_days": 365}),
        ("calculate_var", {"lookback_days": 365, "confidence": 0.95}),
    ]

    if not planned:
        if intent == "risk_summary":
            planned.extend(
                PlannedToolCall(name=name, arguments=args, call_id=None) for name, args in _RISK_BATTERY
            )
        elif intent in intent_to_tool and intent_to_tool[intent] is not None:
            name, args = intent_to_tool[intent]
            planned.append(PlannedToolCall(name=name, arguments=args, call_id=None))

    elif intent == "risk_summary":
        # The planner chose at least one tool for a risk question (often just
        # benchmark_comparison or one of the risk tools). Ensure the full risk
        # battery is included so the canvas widget has real numbers to render
        # instead of dashes. Skip any tool the planner already picked to keep
        # the dispatch idempotent.
        already = {p["name"] for p in planned}
        for name, args in _RISK_BATTERY:
            if name not in already:
                planned.append(PlannedToolCall(name=name, arguments=args, call_id=None))

    log.info("planner_done", extra={"intent": intent, "tools": [p["name"] for p in planned]})
    return {"planned_tool_calls": planned, "model_name": resp.model}


# --- tool_executor --------------------------------------------------------


async def tool_executor_node(state: AgentState, ctx: ToolContext) -> dict[str, Any]:
    planned = state.get("planned_tool_calls", [])
    results: list[dict[str, Any]] = []
    errors = list(state.get("errors", []))

    for call in planned:
        envelope = await dispatch(call["name"], call.get("arguments", {}), ctx)
        record = {
            "tool": envelope.tool,
            "ok": envelope.ok,
            "input": call.get("arguments", {}),
            "data": envelope.data.model_dump(mode="json") if envelope.data is not None else None,
            "error": envelope.error.model_dump() if envelope.error is not None else None,
            "meta": envelope.meta.model_dump(mode="json"),
        }
        results.append(record)
        if not envelope.ok and envelope.error is not None:
            errors.append({"tool": envelope.tool, "code": envelope.error.code, "message": envelope.error.message})

    return {"tool_results": results, "errors": errors}


# --- canvas_resolver ------------------------------------------------------


def canvas_resolver_node(state: AgentState) -> dict[str, Any]:
    intent = state.get("intent")
    results = state.get("tool_results", [])
    canvas = resolve_canvas(intent, results, state["portfolio"])
    return {"canvas_payload": canvas}


# --- response_synthesizer -------------------------------------------------


async def response_synthesizer_node(state: AgentState) -> dict[str, Any]:
    intent = state.get("intent") or "qa"
    results = state.get("tool_results", [])
    history = state.get("chat_history") or []

    if intent == "greet" and not results:
        return {
            "assistant_message": "Hi! I'm your portfolio copilot. Ask about risk, returns, "
            "diversification, or run a what-if change."
        }

    # Holdings is a deterministic, no-compute intent. The canvas resolver
    # already renders the table; here we emit a short summary so the chat
    # column stays in sync with the canvas instead of saying "no tool output".
    if intent == "holdings" and not results:
        return {"assistant_message": _holdings_message(state["portfolio"])}

    payload_blob = {
        "user_message": state.get("user_message", ""),
        "intent": intent,
        "tool_outputs": results,
    }
    user_content = (
        f"{_history_block(history)}"
        "Answer the user based ONLY on these tool outputs.\n\n"
        f"```json\n{json.dumps(payload_blob, default=str)[:14000]}\n```"
    )

    provider = get_llm_provider()
    try:
        resp = await provider.complete(
            system=SYNTHESIZER_SYSTEM,
            user=user_content,
            temperature=0.2,
            max_tokens=400,
        )
        content = (resp.text or "").strip()
        model_used = resp.model
    except Exception as exc:  # noqa: BLE001
        log.exception("synth_llm_failed", extra={"err_message": str(exc)})
        content = _fallback_message(intent, results)
        model_used = state.get("model_name") or provider.default_model

    if not content:
        content = _fallback_message(intent, results)
    return {"assistant_message": content, "model_name": model_used}


def _fallback_message(intent: str, results: list[dict[str, Any]]) -> str:
    if not results:
        return "I wasn't able to complete that analysis just now. Try asking about risk, sectors, or benchmark performance."
    parts = []
    for r in results:
        if r["ok"] and r.get("data"):
            parts.append(f"{r['tool']} computed successfully.")
        elif r.get("error"):
            parts.append(f"{r['tool']} failed: {r['error'].get('message')}")
    return " ".join(parts) or "Analysis completed."


def _holdings_message(portfolio: PortfolioSnapshot) -> str:
    """Deterministic chat summary for the 'holdings' intent.

    Lists the top weights so the chat column stays in sync with the holdings
    table shown on the canvas. Pure Python — no LLM, no tool, no math.
    """
    holdings = sorted(portfolio.holdings, key=lambda h: h.weight, reverse=True)
    total = len(holdings)
    if total == 0:
        return "Your portfolio is empty. Upload a CSV/XLSX to get started."

    top = holdings[:5]
    bits = ", ".join(f"{h.symbol} {h.weight * 100:.1f}%" for h in top)
    more = f" and {total - len(top)} more" if total > len(top) else ""
    return (
        f"You have {total} position{'s' if total != 1 else ''}. "
        f"The largest are {bits}{more}. The full breakdown is on the canvas."
    )
