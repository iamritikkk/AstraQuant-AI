"""Risk tools: volatility, max drawdown, Value-at-Risk."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import norm

from app.core.errors import ComputationError
from app.schemas.analysis import (
    CalculateMaxDrawdownInput,
    CalculateMaxDrawdownOutput,
    CalculateVaRInput,
    CalculateVaROutput,
    CalculateVolatilityInput,
    CalculateVolatilityOutput,
    DrawdownSeriesPoint,
    VolatilityContribution,
)
from app.tools._common import (
    annualize_volatility,
    ensure_min_observations,
    load_portfolio_prices,
    portfolio_returns_series,
)
from app.tools.registry import Tool, ToolContext, register_tool


@register_tool
class CalculateVolatility(Tool):
    name = "calculate_volatility"
    description = (
        "Compute the portfolio's annualized volatility and each holding's contribution to it. "
        "Use when the user asks about risk, standard deviation, volatility, or how risky positions are."
    )
    InputModel = CalculateVolatilityInput
    OutputModel = CalculateVolatilityOutput

    async def run(self, ctx: ToolContext, payload: CalculateVolatilityInput) -> CalculateVolatilityOutput:
        prices = await load_portfolio_prices(ctx.portfolio, ctx.market_data, payload.lookback_days)
        weights = ctx.portfolio.weight_map()

        cols = [c for c in prices.close_prices.columns if c in weights and weights[c] > 0]
        if not cols:
            raise ComputationError("No overlap between portfolio symbols and fetched prices")

        px = prices.close_prices[cols]
        daily_rets = px.pct_change(fill_method=None).dropna(how="all").fillna(0.0)
        ensure_min_observations(daily_rets, 30, "volatility")

        w = np.array([weights[c] for c in cols], dtype=float)
        w = w / w.sum()

        cov = daily_rets.cov().values
        port_var = float(w @ cov @ w)
        daily_vol = float(np.sqrt(max(port_var, 0.0)))
        annual_vol = float(daily_vol * np.sqrt(252))

        # Marginal contribution to risk: w_i * (Sigma @ w)_i / sigma_p, annualized.
        contributions: list[VolatilityContribution] = []
        if daily_vol > 0:
            marg = cov @ w
            for i, sym in enumerate(cols):
                contrib_daily = float(w[i] * marg[i] / daily_vol)
                contributions.append(
                    VolatilityContribution(
                        symbol=sym,
                        weight=float(w[i]),
                        annual_volatility=float(daily_rets[sym].std(ddof=1) * np.sqrt(252)),
                        contribution=float(contrib_daily * np.sqrt(252)),
                    )
                )

        contributions.sort(key=lambda c: c.contribution, reverse=True)

        return CalculateVolatilityOutput(
            annual_volatility=annual_vol,
            daily_volatility=daily_vol,
            contributions=contributions,
            lookback_days=payload.lookback_days,
        )


@register_tool
class CalculateMaxDrawdown(Tool):
    name = "calculate_max_drawdown"
    description = (
        "Compute the maximum drawdown of the portfolio over a lookback window, including the "
        "peak date, trough date, recovery date (if any) and the full drawdown series. Use when "
        "the user asks about drawdown, worst loss, peak-to-trough."
    )
    InputModel = CalculateMaxDrawdownInput
    OutputModel = CalculateMaxDrawdownOutput

    async def run(self, ctx: ToolContext, payload: CalculateMaxDrawdownInput) -> CalculateMaxDrawdownOutput:
        prices = await load_portfolio_prices(ctx.portfolio, ctx.market_data, payload.lookback_days)
        returns = portfolio_returns_series(prices.close_prices, ctx.portfolio.weight_map())
        ensure_min_observations(returns, 30, "max drawdown")

        equity = (100.0 * (1.0 + returns).cumprod())
        running_peak = equity.cummax()
        drawdown = equity / running_peak - 1.0

        trough_ts = drawdown.idxmin()
        max_dd = float(drawdown.loc[trough_ts])
        peak_ts = equity.loc[:trough_ts].idxmax()

        recovery_ts: pd.Timestamp | None = None
        peak_value = equity.loc[peak_ts]
        post = equity.loc[trough_ts:]
        recovered = post[post >= peak_value]
        if not recovered.empty:
            recovery_ts = recovered.index[0]

        series = [
            DrawdownSeriesPoint(
                date=pd.Timestamp(ts).date().isoformat(),
                portfolio_value=float(equity.loc[ts]),
                drawdown=float(drawdown.loc[ts]),
            )
            for ts in drawdown.index
        ]

        return CalculateMaxDrawdownOutput(
            max_drawdown=max_dd,
            peak_date=pd.Timestamp(peak_ts).date().isoformat(),
            trough_date=pd.Timestamp(trough_ts).date().isoformat(),
            recovery_date=pd.Timestamp(recovery_ts).date().isoformat() if recovery_ts is not None else None,
            series=series,
            lookback_days=payload.lookback_days,
        )


@register_tool
class CalculateVaR(Tool):
    name = "calculate_var"
    description = (
        "Compute one-day historical and parametric Value-at-Risk (VaR) and historical "
        "Conditional VaR (CVaR / expected shortfall) at the requested confidence level. "
        "Use when the user asks about tail risk, VaR, downside, worst expected loss."
    )
    InputModel = CalculateVaRInput
    OutputModel = CalculateVaROutput

    async def run(self, ctx: ToolContext, payload: CalculateVaRInput) -> CalculateVaROutput:
        prices = await load_portfolio_prices(ctx.portfolio, ctx.market_data, payload.lookback_days)
        returns = portfolio_returns_series(prices.close_prices, ctx.portfolio.weight_map())
        ensure_min_observations(returns, 60, "VaR")

        confidence = payload.confidence
        alpha = 1.0 - confidence

        hist_var = float(-np.quantile(returns.values, alpha))
        worst = returns[returns <= -hist_var]
        hist_cvar = float(-worst.mean()) if not worst.empty else hist_var

        mu = float(returns.mean())
        sigma = float(returns.std(ddof=1))
        z = float(norm.ppf(alpha))
        param_var = float(-(mu + sigma * z))

        return CalculateVaROutput(
            historical_var=hist_var,
            parametric_var=max(param_var, 0.0),
            historical_cvar=max(hist_cvar, 0.0),
            confidence=confidence,
            lookback_days=payload.lookback_days,
        )


__all__ = ["CalculateVolatility", "CalculateMaxDrawdown", "CalculateVaR"]
_ = annualize_volatility  # keep import while still useful elsewhere
