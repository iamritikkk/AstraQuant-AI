"""Direct deterministic tool invocation + simulate route.

These routes bypass the LLM entirely and dispatch a tool by name on the
session's current portfolio. Useful for: client "Run again" buttons,
debugging, and dedicated UI controls (e.g., what-if panel).
"""

from __future__ import annotations

from pathlib import Path
import json
from typing import Any

from fastapi import APIRouter, Body

from app.core.errors import ToolNotFoundError
from app.core.logging import get_logger
from app.schemas.analysis import ToolResultEnvelope
from app.schemas.portfolio import SimulateRequest
from app.services.market_data_service import get_market_data_service
from app.services.session_service import get_session_store
from app.tools.registry import ToolContext, dispatch, get_registry

log = get_logger(__name__)
router = APIRouter(prefix="/analysis", tags=["analysis"])


_SECTOR_MAP: dict[str, str] | None = None


def _sector_map() -> dict[str, str]:
    global _SECTOR_MAP
    if _SECTOR_MAP is None:
        here = Path(__file__).resolve().parent.parent.parent
        _SECTOR_MAP = json.loads((here / "data" / "sector_map.json").read_text())["sectors"]
    return _SECTOR_MAP


@router.get("/tools")
async def list_tools() -> dict[str, Any]:
    return {
        "tools": [
            {"name": t.name, "description": t.description}
            for t in get_registry().values()
        ]
    }


@router.post("/{tool_name}")
async def run_tool(tool_name: str, payload: dict[str, Any] = Body(default_factory=dict)) -> ToolResultEnvelope:
    if tool_name not in get_registry():
        raise ToolNotFoundError(f"Unknown tool: {tool_name}")
    session_id = payload.pop("session_id", None)
    if not session_id:
        raise ToolNotFoundError("session_id required in request body")

    store = get_session_store()
    session = await store.get(session_id)

    ctx = ToolContext(
        portfolio=session.portfolio,
        market_data=get_market_data_service(),
        sector_map=_sector_map(),
    )
    return await dispatch(tool_name, payload, ctx)


@router.post("/simulate/run")
async def simulate(payload: SimulateRequest) -> ToolResultEnvelope:
    store = get_session_store()
    session = await store.get(payload.session_id)
    ctx = ToolContext(
        portfolio=session.portfolio,
        market_data=get_market_data_service(),
        sector_map=_sector_map(),
    )
    return await dispatch(
        "simulate_rebalancing",
        {
            "changes": [c.model_dump() for c in payload.changes],
            "lookback_days": 365,
        },
        ctx,
    )
