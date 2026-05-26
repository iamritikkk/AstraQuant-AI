"""simulate_rebalancing: what-if analysis on an alternative weight vector.

Builds a temporary PortfolioSnapshot reflecting the requested changes, runs the
key risk/return metrics on both the original and the proposed portfolio, and
returns a structured before/after delta the canvas can render.
"""

from __future__ import annotations

from copy import deepcopy

import numpy as np
import pandas as pd

from app.core.constants import BENCHMARK_ALIASES, NIFTY50_TICKER
from app.core.errors import ComputationError, InvalidInputError
from app.schemas.analysis import (
    SectorWeight,
    SimulateRebalancingInput,
    SimulateRebalancingMetricDelta,
    SimulateRebalancingOutput,
)
from app.schemas.portfolio import Holding, PortfolioSnapshot
from app.tools._common import (
    annualize_return,
    annualize_volatility,
    ensure_min_observations,
    portfolio_returns_series,
    safe_divide,
)
from app.tools.registry import Tool, ToolContext, register_tool


def _rebuild_snapshot(original: PortfolioSnapshot, changes: list, sector_map: dict[str, str]) -> PortfolioSnapshot:
    weights = dict(original.weight_map())
    quantity = {h.symbol: h.quantity for h in original.holdings}

    for ch in changes:
        weights[ch.symbol] = float(ch.new_weight)
        quantity.setdefault(ch.symbol, None)

    weights = {s: w for s, w in weights.items() if w > 0}
    total = sum(weights.values())
    if total <= 0:
        raise InvalidInputError("Rebalanced weights sum to zero")
    weights = {s: w / total for s, w in weights.items()}

    holdings = [
        Holding(
            symbol=s,
            quantity=quantity.get(s),
            weight=round(w, 8),
            sector=sector_map.get(s),
            name=None,
        )
        for s, w in weights.items()
    ]
    drift = 1.0 - sum(h.weight for h in holdings)
    if abs(drift) > 1e-9 and holdings:
        largest_idx = max(range(len(holdings)), key=lambda i: holdings[i].weight)
        b = holdings[largest_idx]
        holdings[largest_idx] = Holding(
            symbol=b.symbol,
            quantity=b.quantity,
            weight=round(b.weight + drift, 8),
            sector=b.sector,
            name=b.name,
        )

    return PortfolioSnapshot(holdings=holdings, source="simulation")


def _sector_breakdown(portfolio: PortfolioSnapshot, sector_map: dict[str, str]) -> list[SectorWeight]:
    bucket: dict[str, float] = {}
    syms: dict[str, list[str]] = {}
    for h in portfolio.holdings:
        sec = sector_map.get(h.symbol, "Unknown")
        bucket[sec] = bucket.get(sec, 0.0) + h.weight
        syms.setdefault(sec, []).append(h.symbol)
    return sorted(
        (SectorWeight(sector=s, weight=float(w), symbols=sorted(syms[s])) for s, w in bucket.items()),
        key=lambda x: x.weight,
        reverse=True,
    )


def _compute_metrics(
    snapshot: PortfolioSnapshot,
    prices: pd.DataFrame,
    bench_rets: pd.Series,
    risk_free_rate: float,
) -> dict[str, float]:
    weights = snapshot.weight_map()
    rets = portfolio_returns_series(prices, weights)
    ensure_min_observations(rets, 30, "simulation metrics")

    joined = pd.concat([rets, bench_rets], axis=1, join="inner").dropna()
    joined.columns = ["portfolio", "benchmark"]

    ann_ret = annualize_return(rets)
    ann_vol = annualize_volatility(rets)
    sharpe = safe_divide(ann_ret - risk_free_rate, ann_vol)

    equity = (1.0 + rets).cumprod()
    drawdown = equity / equity.cummax() - 1.0
    max_dd = float(drawdown.min()) if not drawdown.empty else 0.0

    x = joined["benchmark"].values
    y = joined["portfolio"].values
    if len(x) >= 2:
        cov = float(np.cov(x, y, ddof=1)[0, 1])
        var_x = float(np.var(x, ddof=1))
        beta = safe_divide(cov, var_x)
    else:
        beta = 0.0

    return {
        "annual_return": float(ann_ret),
        "annual_volatility": float(ann_vol),
        "sharpe": float(sharpe),
        "max_drawdown": float(max_dd),
        "beta_vs_benchmark": float(beta),
    }


@register_tool
class SimulateRebalancing(Tool):
    name = "simulate_rebalancing"
    description = (
        "Run a what-if simulation: apply the requested per-symbol weight changes, normalize, "
        "and recompute Sharpe / volatility / drawdown / sector exposure on the proposed "
        "portfolio. Returns before/after metric deltas and the new sector breakdown. "
        "Use when the user asks 'what happens if I add X' or 'reduce Y to Z%'."
    )
    InputModel = SimulateRebalancingInput
    OutputModel = SimulateRebalancingOutput

    async def run(
        self, ctx: ToolContext, payload: SimulateRebalancingInput
    ) -> SimulateRebalancingOutput:
        before = ctx.portfolio
        after = _rebuild_snapshot(before, payload.changes, ctx.sector_map)

        all_symbols = sorted({*before.symbols, *after.symbols})
        prices_result = await ctx.market_data.get_prices(all_symbols, payload.lookback_days)
        prices = prices_result.close_prices

        bench_ticker = BENCHMARK_ALIASES.get(payload.benchmark.strip().lower(), payload.benchmark)
        bench_series = await ctx.market_data.get_benchmark_prices(bench_ticker, payload.lookback_days)
        bench_rets = bench_series.pct_change(fill_method=None).dropna()

        before_metrics = _compute_metrics(before, prices, bench_rets, payload.risk_free_rate)
        after_metrics = _compute_metrics(after, prices, bench_rets, payload.risk_free_rate)

        metric_labels = [
            ("Annualized return", "annual_return"),
            ("Annualized volatility", "annual_volatility"),
            ("Sharpe ratio", "sharpe"),
            ("Max drawdown", "max_drawdown"),
            ("Beta vs benchmark", "beta_vs_benchmark"),
        ]
        metrics: list[SimulateRebalancingMetricDelta] = []
        for label, key in metric_labels:
            b = before_metrics.get(key)
            a = after_metrics.get(key)
            delta = (a - b) if (a is not None and b is not None) else None
            metrics.append(
                SimulateRebalancingMetricDelta(label=label, before=b, after=a, delta=delta)
            )

        return SimulateRebalancingOutput(
            before_weights={h.symbol: h.weight for h in before.holdings},
            after_weights={h.symbol: h.weight for h in after.holdings},
            sector_before=_sector_breakdown(before, ctx.sector_map),
            sector_after=_sector_breakdown(after, ctx.sector_map),
            metrics=metrics,
            lookback_days=payload.lookback_days,
        )


_ = deepcopy
_ = NIFTY50_TICKER
_ = ComputationError
