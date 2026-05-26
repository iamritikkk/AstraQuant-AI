"""Risk-adjusted return ratios: Sharpe (extensible to Sortino later)."""

from __future__ import annotations

import numpy as np

from app.schemas.analysis import (
    CalculateSharpeInput,
    CalculateSharpeOutput,
)
from app.tools._common import (
    annualize_return,
    annualize_volatility,
    ensure_min_observations,
    load_portfolio_prices,
    portfolio_returns_series,
    safe_divide,
)
from app.tools.registry import Tool, ToolContext, register_tool


@register_tool
class CalculateSharpe(Tool):
    name = "calculate_sharpe_ratio"
    description = (
        "Compute the annualized Sharpe ratio of the portfolio over a lookback window. "
        "Inputs include an annual risk-free rate (defaults to 7%, RBI ~repo level). "
        "Use when the user asks about Sharpe, risk-adjusted return, or 'is this portfolio worth it'."
    )
    InputModel = CalculateSharpeInput
    OutputModel = CalculateSharpeOutput

    async def run(self, ctx: ToolContext, payload: CalculateSharpeInput) -> CalculateSharpeOutput:
        prices = await load_portfolio_prices(ctx.portfolio, ctx.market_data, payload.lookback_days)
        returns = portfolio_returns_series(prices.close_prices, ctx.portfolio.weight_map())
        ensure_min_observations(returns, 30, "Sharpe ratio")

        ann_return = annualize_return(returns)
        ann_vol = annualize_volatility(returns)

        sharpe = safe_divide(ann_return - payload.risk_free_rate, ann_vol)

        return CalculateSharpeOutput(
            sharpe=float(sharpe),
            annual_return=float(ann_return),
            annual_volatility=float(ann_vol),
            risk_free_rate=float(payload.risk_free_rate),
            lookback_days=payload.lookback_days,
        )


_ = np  # silence unused-import on slim builds
