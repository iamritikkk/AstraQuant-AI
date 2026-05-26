"""LangGraph compiled workflow.

Edges (state transitions):
  START -> intent_classifier -> tool_planner -> [tool_executor ->] canvas_resolver -> response_synthesizer -> END

We use LangGraph's StateGraph with a TypedDict-shaped state. The tool executor
needs a per-invocation `ToolContext`, so we expose `run_agent(state, ctx)`
that closes over the context and runs the graph.
"""

from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph

from app.agent.nodes import (
    canvas_resolver_node,
    intent_classifier_node,
    response_synthesizer_node,
    tool_executor_node,
    tool_planner_node,
)
from app.agent.state import AgentState
from app.core.logging import get_logger
from app.tools.registry import ToolContext

log = get_logger(__name__)


def _build_graph(ctx: ToolContext):
    builder: StateGraph = StateGraph(AgentState)

    async def _intent(state: AgentState) -> dict[str, Any]:
        return await intent_classifier_node(state)

    async def _plan(state: AgentState) -> dict[str, Any]:
        return await tool_planner_node(state)

    async def _exec(state: AgentState) -> dict[str, Any]:
        return await tool_executor_node(state, ctx)

    def _canvas(state: AgentState) -> dict[str, Any]:
        return canvas_resolver_node(state)

    async def _synth(state: AgentState) -> dict[str, Any]:
        return await response_synthesizer_node(state)

    builder.add_node("intent_classifier", _intent)
    builder.add_node("tool_planner", _plan)
    builder.add_node("tool_executor", _exec)
    builder.add_node("canvas_resolver", _canvas)
    builder.add_node("response_synthesizer", _synth)

    builder.add_edge(START, "intent_classifier")
    builder.add_edge("intent_classifier", "tool_planner")

    def _route_after_plan(state: AgentState) -> str:
        return "tool_executor" if state.get("planned_tool_calls") else "canvas_resolver"

    builder.add_conditional_edges("tool_planner", _route_after_plan, {
        "tool_executor": "tool_executor",
        "canvas_resolver": "canvas_resolver",
    })
    builder.add_edge("tool_executor", "canvas_resolver")
    builder.add_edge("canvas_resolver", "response_synthesizer")
    builder.add_edge("response_synthesizer", END)

    return builder.compile()


async def run_agent(state: AgentState, ctx: ToolContext) -> AgentState:
    graph = _build_graph(ctx)
    final = await graph.ainvoke(state)
    return final  # type: ignore[return-value]
