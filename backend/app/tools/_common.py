"""Helpers shared by deterministic tools.

These functions transform raw price frames into the portfolio time series and
basic moments. They are deliberately tiny so each tool's logic stays focused.
All math lives here or in individual tool files; never in the agent layer.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from app.core.constants import TRADING_DAYS_PER_YEAR
from app.core.errors import ComputationError, MarketDataUnavailableError
from app.schemas.portfolio import PortfolioSnapshot
from app.services.market_data_service import MarketDataService, PriceFetchResult


async def load_portfolio_prices(
    portfolio: PortfolioSnapshot,
    market_data: MarketDataService,
    lookback_days: int,
) -> PriceFetchResult:
    if not portfolio.symbols:
        raise ComputationError("Portfolio has no symbols")
    return await market_data.get_prices(portfolio.symbols, lookback_days)


def portfolio_returns_series(prices: pd.DataFrame, weight_map: dict[str, float]) -> pd.Series:
    """Compute the daily simple-return series for the portfolio.

    `prices` is a date-indexed DataFrame of close prices. Columns missing from
    `weight_map` are dropped; weights are renormalized so they sum to 1.0
    across the surviving columns.
    """
    if prices.empty:
        raise ComputationError("Empty price frame")

    cols = [c for c in prices.columns if c in weight_map and weight_map[c] > 0]
    if not cols:
        raise ComputationError("No overlap between portfolio symbols and fetched prices")

    px = prices[cols].copy().sort_index()
    raw_weights = np.array([weight_map[c] for c in cols], dtype=float)
    raw_weights = raw_weights / raw_weights.sum()

    daily = px.pct_change(fill_method=None).dropna(how="all").fillna(0.0)
    portfolio = (daily.values * raw_weights).sum(axis=1)
    return pd.Series(portfolio, index=daily.index, name="portfolio_return")


def cumulative_value(returns: pd.Series, base: float = 100.0) -> pd.Series:
    return base * (1.0 + returns).cumprod()


def annualize_return(returns: pd.Series) -> float:
    if returns.empty:
        return 0.0
    mean = float(returns.mean())
    return float((1.0 + mean) ** TRADING_DAYS_PER_YEAR - 1.0)


def annualize_volatility(returns: pd.Series) -> float:
    if returns.empty:
        return 0.0
    return float(returns.std(ddof=1) * np.sqrt(TRADING_DAYS_PER_YEAR))


def safe_divide(numer: float, denom: float) -> float:
    if denom == 0 or not np.isfinite(denom):
        return 0.0
    return numer / denom


def ensure_min_observations(returns: pd.Series, min_obs: int, what: str) -> None:
    if len(returns) < min_obs:
        raise ComputationError(
            f"Not enough observations to compute {what}: have {len(returns)}, need >= {min_obs}",
        )


__all__ = [
    "load_portfolio_prices",
    "portfolio_returns_series",
    "cumulative_value",
    "annualize_return",
    "annualize_volatility",
    "safe_divide",
    "ensure_min_observations",
    "MarketDataUnavailableError",
]
