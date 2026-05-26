"""Map (intent, tool results) -> CanvasPayload.

Purely deterministic; no LLM. Adding a new canvas widget is one new mapping.
"""

from __future__ import annotations

from typing import Any

from app.schemas.canvas import (
    BenchmarkData,
    BenchmarkPoint,
    CanvasPayload,
    CorrelationData,
    DrawdownData,
    DrawdownPoint,
    HoldingsData,
    HoldingsRow,
    RiskSummaryData,
    SectorData,
    SectorSlice,
    WhatIfData,
    WhatIfDelta,
)
from app.schemas.portfolio import PortfolioSnapshot


_TOOL_TO_INTENT_PRIORITY = [
    ("simulate_rebalancing", "what_if"),
    ("benchmark_comparison", "benchmark"),
    ("calculate_correlation_matrix", "correlation"),
    ("calculate_sector_exposure", "diversification"),
    ("calculate_max_drawdown", "drawdown"),
    ("calculate_var", "var"),
    ("calculate_volatility", "volatility"),
    ("calculate_sharpe_ratio", "sharpe"),
    ("calculate_returns", "returns"),
]


def resolve_canvas(
    intent: str | None,
    tool_results: list[dict[str, Any]],
    portfolio: PortfolioSnapshot,
) -> CanvasPayload | None:
    """Pick the most relevant canvas widget for the available tool outputs.

    Strategy: a small priority list of (tool_name -> intent) determines which
    canvas to build. We always fall back to the holdings widget if nothing
    matches but the portfolio is loaded.
    """
    by_tool: dict[str, dict[str, Any]] = {}
    for tr in tool_results:
        if tr.get("ok") and tr.get("data") is not None:
            by_tool.setdefault(tr["tool"], tr)

    if not by_tool:
        return _holdings_canvas(portfolio)

    if "simulate_rebalancing" in by_tool:
        return _what_if(by_tool["simulate_rebalancing"]["data"])

    # Only render the risk_summary widget when at least one of the actual risk
    # tools ran. Otherwise the widget paints all fields as `—` and the user
    # sees an empty card. Fall through to the priority list so the widget
    # matches whatever data we actually have (e.g. benchmark chart).
    risk_keys = {"calculate_volatility", "calculate_sharpe_ratio", "calculate_max_drawdown", "calculate_var"}
    risk_hits = risk_keys & by_tool.keys()
    if (intent == "risk_summary" and risk_hits) or len(risk_hits) >= 2:
        return _risk_summary(by_tool)

    for tool_name, mapped_intent in _TOOL_TO_INTENT_PRIORITY:
        if tool_name in by_tool:
            data = by_tool[tool_name]["data"]
            if mapped_intent == "benchmark":
                return _benchmark(data)
            if mapped_intent == "correlation":
                return _correlation(data)
            if mapped_intent == "diversification":
                return _sector(data)
            if mapped_intent == "drawdown":
                return _drawdown(data)
            if mapped_intent in {"volatility", "sharpe", "var", "returns"}:
                return _risk_summary(by_tool)

    return _holdings_canvas(portfolio)


# --- helpers ---------------------------------------------------------------


def _holdings_canvas(portfolio: PortfolioSnapshot) -> CanvasPayload:
    rows = [
        HoldingsRow(
            symbol=h.symbol,
            name=h.name,
            sector=h.sector,
            weight=h.weight,
            quantity=h.quantity,
        )
        for h in portfolio.holdings
    ]
    return {"type": "holdings", "data": HoldingsData(rows=rows, total_holdings=len(rows)).model_dump()}


def _risk_summary(by_tool: dict[str, dict[str, Any]]) -> CanvasPayload:
    vol = by_tool.get("calculate_volatility", {}).get("data") or {}
    sharpe = by_tool.get("calculate_sharpe_ratio", {}).get("data") or {}
    drawdown = by_tool.get("calculate_max_drawdown", {}).get("data") or {}
    var_d = by_tool.get("calculate_var", {}).get("data") or {}
    returns = by_tool.get("calculate_returns", {}).get("data") or {}

    lookback = (
        vol.get("lookback_days")
        or sharpe.get("lookback_days")
        or drawdown.get("lookback_days")
        or var_d.get("lookback_days")
        or returns.get("lookback_days")
        or 365
    )

    data = RiskSummaryData(
        annual_return=sharpe.get("annual_return") or returns.get("annualized_return"),
        annual_volatility=sharpe.get("annual_volatility") or vol.get("annual_volatility"),
        sharpe_ratio=sharpe.get("sharpe"),
        max_drawdown=drawdown.get("max_drawdown"),
        var_95=var_d.get("historical_var") if var_d.get("confidence") in (None, 0.95) else None,
        var_99=var_d.get("historical_var") if var_d.get("confidence") == 0.99 else None,
        lookback_days=int(lookback),
        symbols_used=list(vol.get("contributions", []) and [c["symbol"] for c in vol["contributions"]]),
    )
    return {"type": "risk_summary", "data": data.model_dump()}


def _drawdown(data: dict[str, Any]) -> CanvasPayload:
    series = [
        DrawdownPoint(date=p["date"], drawdown=p["drawdown"], portfolio_value=p["portfolio_value"])
        for p in data.get("series", [])
    ]
    payload = DrawdownData(
        max_drawdown=data["max_drawdown"],
        peak_date=data["peak_date"],
        trough_date=data["trough_date"],
        recovery_date=data.get("recovery_date"),
        series=series,
        lookback_days=data["lookback_days"],
    )
    return {"type": "drawdown", "data": payload.model_dump()}


def _sector(data: dict[str, Any]) -> CanvasPayload:
    slices = [
        SectorSlice(sector=s["sector"], weight=s["weight"], symbols=s["symbols"])
        for s in data.get("sectors", [])
    ]
    payload = SectorData(
        slices=slices,
        hhi=data["hhi"],
        top_sector=data["top_sector"],
        top_sector_weight=data["top_sector_weight"],
    )
    return {"type": "sector", "data": payload.model_dump()}


def _correlation(data: dict[str, Any]) -> CanvasPayload:
    payload = CorrelationData(
        symbols=data["symbols"],
        matrix=data["matrix"],
        lookback_days=data["lookback_days"],
        average_correlation=data["average_correlation"],
    )
    return {"type": "correlation", "data": payload.model_dump()}


def _benchmark(data: dict[str, Any]) -> CanvasPayload:
    series = [
        BenchmarkPoint(date=p["date"], portfolio=p["portfolio"], benchmark=p["benchmark"])
        for p in data.get("series", [])
    ]
    payload = BenchmarkData(
        benchmark_symbol=data["benchmark_symbol"],
        benchmark_label=data["benchmark_label"],
        lookback_days=data["lookback_days"],
        portfolio_return=data["portfolio_return"],
        benchmark_return=data["benchmark_return"],
        alpha=data["alpha"],
        beta=data["beta"],
        tracking_error=data["tracking_error"],
        series=series,
    )
    return {"type": "benchmark", "data": payload.model_dump()}


def _what_if(data: dict[str, Any]) -> CanvasPayload:
    metrics = [
        WhatIfDelta(label=m["label"], before=m.get("before"), after=m.get("after"), delta=m.get("delta"))
        for m in data.get("metrics", [])
    ]
    sector_before = [
        SectorSlice(sector=s["sector"], weight=s["weight"], symbols=s["symbols"])
        for s in data.get("sector_before", [])
    ]
    sector_after = [
        SectorSlice(sector=s["sector"], weight=s["weight"], symbols=s["symbols"])
        for s in data.get("sector_after", [])
    ]
    payload = WhatIfData(
        description=None,
        before_weights=data["before_weights"],
        after_weights=data["after_weights"],
        metrics=metrics,
        sector_before=sector_before,
        sector_after=sector_after,
    )
    return {"type": "what_if", "data": payload.model_dump()}
