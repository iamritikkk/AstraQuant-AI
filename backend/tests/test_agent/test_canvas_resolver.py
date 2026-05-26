"""Tests for the deterministic canvas resolver — no LLM, no network."""

from __future__ import annotations

import asyncio

import app.tools  # registers tools  # noqa: F401
from app.agent.intent_router import resolve_canvas
from app.schemas.analysis import (
    CalculateSectorExposureInput,
    CalculateVolatilityInput,
)
from app.tools.registry import dispatch


def _run(coro):
    return asyncio.run(coro)


def test_resolver_picks_sector(tool_ctx, portfolio):
    env = _run(
        dispatch("calculate_sector_exposure", CalculateSectorExposureInput().model_dump(), tool_ctx)
    )
    results = [
        {"tool": env.tool, "ok": env.ok, "data": env.data.model_dump() if env.data else None, "input": {}, "error": None, "meta": {}}
    ]
    canvas = resolve_canvas("diversification", results, portfolio)
    assert canvas is not None
    assert canvas["type"] == "sector"
    assert canvas["data"]["top_sector"] in {"Energy", "IT", "Financial Services"}


def test_resolver_falls_back_to_holdings(portfolio):
    canvas = resolve_canvas(None, [], portfolio)
    assert canvas is not None
    assert canvas["type"] == "holdings"
    assert canvas["data"]["total_holdings"] == 4


def test_resolver_aggregates_risk_summary(tool_ctx, portfolio):
    vol_env = _run(
        dispatch("calculate_volatility", CalculateVolatilityInput(lookback_days=365).model_dump(), tool_ctx)
    )
    sharpe_env = _run(
        dispatch(
            "calculate_sharpe_ratio",
            {"lookback_days": 365, "risk_free_rate": 0.07},
            tool_ctx,
        )
    )
    results = [
        {"tool": vol_env.tool, "ok": vol_env.ok, "data": vol_env.data.model_dump(), "input": {}, "error": None, "meta": {}},
        {"tool": sharpe_env.tool, "ok": sharpe_env.ok, "data": sharpe_env.data.model_dump(), "input": {}, "error": None, "meta": {}},
    ]
    canvas = resolve_canvas("risk_summary", results, portfolio)
    assert canvas is not None
    assert canvas["type"] == "risk_summary"
    assert canvas["data"]["annual_volatility"] is not None
