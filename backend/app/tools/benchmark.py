"""Benchmark comparison: portfolio vs an index over the lookback window."""

from __future__ import annotations

import numpy as np
import pandas as pd

from app.core.constants import BENCHMARK_ALIASES, NIFTY50_TICKER
from app.core.errors import ComputationError
from app.schemas.analysis import (
    BenchmarkComparisonInput,
    BenchmarkComparisonOutput,
    BenchmarkSeriesPoint,
)
from app.tools._common import (
    ensure_min_observations,
    load_portfolio_prices,
    portfolio_returns_series,
    safe_divide,
)
from app.tools.registry import Tool, ToolContext, register_tool


_BENCH_LABELS = {
    NIFTY50_TICKER: "NIFTY 50",
    "^NSEBANK": "BANK NIFTY",
    "^NSMIDCP": "NIFTY MIDCAP",
}


@register_tool
class BenchmarkComparison(Tool):
    name = "benchmark_comparison"
    description = (
        "Compare the portfolio's cumulative returns against a benchmark index "
        "(default NIFTY 50). Returns alpha, beta, tracking error, information ratio "
        "and aligned cumulative-value series for charting. Use when the user asks about "
        "beating the market, comparing to Nifty, alpha/beta, or relative performance."
    )
    InputModel = BenchmarkComparisonInput
    OutputModel = BenchmarkComparisonOutput

    async def run(
        self, ctx: ToolContext, payload: BenchmarkComparisonInput
    ) -> BenchmarkComparisonOutput:
        bench_key = payload.benchmark.strip().lower()
        bench_ticker = BENCHMARK_ALIASES.get(bench_key, payload.benchmark)

        prices = await load_portfolio_prices(ctx.portfolio, ctx.market_data, payload.lookback_days)
        port_rets = portfolio_returns_series(prices.close_prices, ctx.portfolio.weight_map())

        bench_series = await ctx.market_data.get_benchmark_prices(bench_ticker, payload.lookback_days)
        bench_rets = bench_series.pct_change(fill_method=None).dropna()

        joined = pd.concat([port_rets, bench_rets], axis=1, join="inner").dropna()
        joined.columns = ["portfolio", "benchmark"]
        ensure_min_observations(joined, 30, "benchmark comparison")

        port_cum = (1.0 + joined["portfolio"]).cumprod() * 100.0
        bench_cum = (1.0 + joined["benchmark"]).cumprod() * 100.0

        # Linear regression of portfolio on benchmark for alpha/beta.
        x = joined["benchmark"].values
        y = joined["portfolio"].values
        cov = float(np.cov(x, y, ddof=1)[0, 1])
        var_x = float(np.var(x, ddof=1))
        beta = safe_divide(cov, var_x)
        alpha_daily = float(y.mean() - beta * x.mean())
        alpha_annual = float((1.0 + alpha_daily) ** 252 - 1.0)

        tracking_error = float(np.std(joined["portfolio"] - joined["benchmark"], ddof=1) * np.sqrt(252))
        information_ratio = safe_divide(
            float((joined["portfolio"] - joined["benchmark"]).mean()) * 252.0,
            tracking_error,
        )

        port_return = float(port_cum.iloc[-1] / 100.0 - 1.0)
        bench_return = float(bench_cum.iloc[-1] / 100.0 - 1.0)

        series: list[BenchmarkSeriesPoint] = []
        for ts in joined.index:
            series.append(
                BenchmarkSeriesPoint(
                    date=pd.Timestamp(ts).date().isoformat(),
                    portfolio=float(port_cum.loc[ts]),
                    benchmark=float(bench_cum.loc[ts]),
                )
            )

        label = _BENCH_LABELS.get(bench_ticker, bench_ticker)

        return BenchmarkComparisonOutput(
            benchmark_symbol=bench_ticker,
            benchmark_label=label,
            portfolio_return=port_return,
            benchmark_return=bench_return,
            alpha=alpha_annual,
            beta=float(beta),
            tracking_error=tracking_error,
            information_ratio=information_ratio,
            series=series,
            lookback_days=payload.lookback_days,
        )


_ = ComputationError  # re-export footprint
