"""calculate_returns: portfolio return series + cumulative + annualized."""

from __future__ import annotations

import pandas as pd

from app.schemas.analysis import (
    CalculateReturnsInput,
    CalculateReturnsOutput,
    ReturnsSeriesPoint,
)
from app.tools._common import (
    annualize_return,
    load_portfolio_prices,
    portfolio_returns_series,
)
from app.tools.registry import Tool, ToolContext, register_tool


@register_tool
class CalculateReturns(Tool):
    name = "calculate_returns"
    description = (
        "Compute the daily simple return series of the user's portfolio over a lookback window, "
        "plus cumulative return and the annualized total return. Use when the user asks about "
        "returns, performance, growth, or wants a value chart."
    )
    InputModel = CalculateReturnsInput
    OutputModel = CalculateReturnsOutput

    async def run(self, ctx: ToolContext, payload: CalculateReturnsInput) -> CalculateReturnsOutput:
        prices = await load_portfolio_prices(ctx.portfolio, ctx.market_data, payload.lookback_days)
        returns = portfolio_returns_series(prices.close_prices, ctx.portfolio.weight_map())

        if payload.frequency == "weekly":
            returns = (1.0 + returns).resample("W-FRI").prod() - 1.0
        elif payload.frequency == "monthly":
            returns = (1.0 + returns).resample("ME").prod() - 1.0

        cumulative = (1.0 + returns).cumprod()
        portfolio_value = (100.0 * cumulative).round(4)

        series: list[ReturnsSeriesPoint] = []
        prev_value = 100.0
        for date, pv in portfolio_value.items():
            daily = float(pv / prev_value - 1.0) if prev_value else None
            series.append(
                ReturnsSeriesPoint(
                    date=pd.Timestamp(date).date().isoformat(),
                    portfolio_value=float(pv),
                    daily_return=daily,
                    cumulative_return=float(pv / 100.0 - 1.0),
                )
            )
            prev_value = float(pv)

        total_return = float(cumulative.iloc[-1] - 1.0) if not cumulative.empty else 0.0
        ann = annualize_return(returns) if payload.frequency == "daily" else float(
            (1.0 + total_return) ** (252.0 / max(len(returns), 1)) - 1.0
        )

        return CalculateReturnsOutput(
            series=series,
            total_return=total_return,
            annualized_return=ann,
            frequency=payload.frequency,
            lookback_days=payload.lookback_days,
        )
