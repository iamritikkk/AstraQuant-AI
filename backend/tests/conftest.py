"""Shared pytest fixtures.

We build a fake `MarketDataService` that returns deterministic synthetic
prices so tool tests never hit the network.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import pytest

from app.schemas.portfolio import Holding, PortfolioSnapshot
from app.services.market_data_service import MarketDataService, PriceFetchResult
from app.tools.registry import ToolContext


class FakeMarketData(MarketDataService):
    """In-memory deterministic MarketDataService for tests."""

    def __init__(self, frame: pd.DataFrame) -> None:
        self._frame = frame.copy()

    async def get_prices(self, symbols, lookback_days):  # type: ignore[override]
        cols = [s for s in symbols if s in self._frame.columns]
        if not cols:
            from app.core.errors import MarketDataUnavailableError

            raise MarketDataUnavailableError("none available", details={"requested": list(symbols)})
        cutoff = self._frame.index.max() - pd.Timedelta(days=lookback_days)
        sliced = self._frame.loc[self._frame.index >= cutoff, cols]
        return PriceFetchResult(
            close_prices=sliced,
            fetched_symbols=cols,
            missing_symbols=[s for s in symbols if s not in cols],
            lookback_days=lookback_days,
        )

    async def get_benchmark_prices(self, benchmark, lookback_days):  # type: ignore[override]
        from app.core.constants import BENCHMARK_ALIASES, NIFTY50_TICKER

        key = BENCHMARK_ALIASES.get(benchmark.lower(), benchmark)
        if key not in self._frame.columns and NIFTY50_TICKER in self._frame.columns:
            key = NIFTY50_TICKER
        if key not in self._frame.columns:
            from app.core.errors import MarketDataUnavailableError

            raise MarketDataUnavailableError(f"benchmark {benchmark} missing")
        cutoff = self._frame.index.max() - pd.Timedelta(days=lookback_days)
        return self._frame.loc[self._frame.index >= cutoff, key]


def _synthetic_prices(symbols: list[str], days: int = 500, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range(end=datetime.utcnow().date(), periods=days)
    out = {}
    for i, sym in enumerate(symbols):
        mu = 0.0003 + 0.0001 * i
        vol = 0.012 + 0.002 * (i % 3)
        rets = rng.normal(loc=mu, scale=vol, size=days)
        prices = 100.0 * np.cumprod(1.0 + rets)
        out[sym] = prices
    return pd.DataFrame(out, index=idx)


@pytest.fixture
def fake_prices():
    syms = ["RELIANCE", "TCS", "HDFCBANK", "INFY", "^NSEI"]
    return _synthetic_prices(syms, days=500)


@pytest.fixture
def portfolio() -> PortfolioSnapshot:
    holdings = [
        Holding(symbol="RELIANCE", weight=0.30, sector="Energy"),
        Holding(symbol="TCS", weight=0.25, sector="IT"),
        Holding(symbol="HDFCBANK", weight=0.25, sector="Financial Services"),
        Holding(symbol="INFY", weight=0.20, sector="IT"),
    ]
    return PortfolioSnapshot(holdings=holdings, source="upload")


@pytest.fixture
def tool_ctx(portfolio, fake_prices) -> ToolContext:
    market = FakeMarketData(fake_prices)
    sector_map = {
        "RELIANCE": "Energy",
        "TCS": "IT",
        "HDFCBANK": "Financial Services",
        "INFY": "IT",
    }
    return ToolContext(portfolio=portfolio, market_data=market, sector_map=sector_map)


@pytest.fixture
def run_async():
    def _run(coro):
        return asyncio.get_event_loop().run_until_complete(coro)

    return _run
