"""Market data service: the only place in the backend that talks to yfinance.

Responsibilities:
- Fetch daily OHLC for a list of NSE symbols + indices.
- Cache each (symbol, lookback_bucket) on disk as parquet for fast reuse.
- Apply bounded retries with exponential backoff via tenacity.
- Normalize the resulting frame so callers always get a clean
  date-indexed `Close` DataFrame.

Tools never call this directly; they receive a `ToolContext` whose price
loader is wired here. Routes use this service to prefetch on upload.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable

import pandas as pd
import yfinance as yf
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential_jitter,
)

from app.core.config import get_settings
from app.core.constants import (
    BENCHMARK_ALIASES,
    NIFTY50_TICKER,
    NSE_SUFFIX,
)
from app.core.errors import MarketDataUnavailableError
from app.core.logging import get_logger

log = get_logger(__name__)


@dataclass(frozen=True)
class PriceFetchResult:
    """Returned by `get_prices`. Always returns a frame; missing symbols are
    reported via `missing_symbols` rather than raised."""

    close_prices: pd.DataFrame  # date-indexed, columns = symbols
    fetched_symbols: list[str]
    missing_symbols: list[str]
    lookback_days: int


class MarketDataService:
    """Single source of truth for price data."""

    def __init__(self, cache_dir: Path, max_retries: int) -> None:
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._max_retries = max_retries
        self._lock = asyncio.Lock()
        self._index_path = cache_dir / "_index.json"

    # ------- public API -------

    @staticmethod
    def yf_symbol(symbol: str) -> str:
        """Convert an NSE-style symbol to the yfinance ticker form.

        Indices already start with `^` and are passed through. Plain NSE
        equity / ETF symbols get the `.NS` suffix.
        """
        s = symbol.strip().upper()
        if s.startswith("^"):
            return s
        if s in BENCHMARK_ALIASES:
            return BENCHMARK_ALIASES[s]
        if s.endswith(NSE_SUFFIX):
            return s
        return f"{s}{NSE_SUFFIX}"

    @staticmethod
    def display_symbol(yf_ticker: str) -> str:
        """Inverse of `yf_symbol` for display: drop the `.NS` suffix."""
        if yf_ticker.startswith("^"):
            return yf_ticker
        if yf_ticker.endswith(NSE_SUFFIX):
            return yf_ticker[: -len(NSE_SUFFIX)]
        return yf_ticker

    async def get_prices(self, symbols: Iterable[str], lookback_days: int) -> PriceFetchResult:
        """Return a DataFrame of daily close prices for `symbols`.

        Missing symbols are tracked separately; callers decide whether to
        proceed or fail. Cached frames are reused if they cover the
        requested window.
        """
        target_syms = sorted({self.yf_symbol(s) for s in symbols if s})
        if not target_syms:
            raise MarketDataUnavailableError("No symbols requested")

        per_symbol_frames: dict[str, pd.Series] = {}
        missing: list[str] = []

        for ticker in target_syms:
            try:
                close = await self._load_close_series(ticker, lookback_days)
                if close is None or close.empty:
                    missing.append(self.display_symbol(ticker))
                    continue
                per_symbol_frames[self.display_symbol(ticker)] = close
            except MarketDataUnavailableError:
                missing.append(self.display_symbol(ticker))
            except Exception as exc:  # noqa: BLE001 - surface but do not blow up the whole batch
                log.exception(
                    "market_data_unexpected",
                    extra={"symbol": ticker, "error": str(exc)},
                )
                missing.append(self.display_symbol(ticker))

        if not per_symbol_frames:
            raise MarketDataUnavailableError(
                "Could not fetch prices for any of the requested symbols",
                details={"missing": missing, "lookback_days": lookback_days},
            )

        combined = pd.concat(per_symbol_frames.values(), axis=1)
        combined.columns = list(per_symbol_frames.keys())
        combined = combined.sort_index().ffill().dropna(how="all")

        return PriceFetchResult(
            close_prices=combined,
            fetched_symbols=list(combined.columns),
            missing_symbols=missing,
            lookback_days=lookback_days,
        )

    async def get_benchmark_prices(self, benchmark: str, lookback_days: int) -> pd.Series:
        ticker = self.yf_symbol(benchmark)
        series = await self._load_close_series(ticker, lookback_days)
        if series is None or series.empty:
            raise MarketDataUnavailableError(f"Benchmark {benchmark} unavailable")
        series.name = ticker
        return series

    # ------- internal -------

    def _cache_path(self, ticker: str, lookback_bucket: str) -> Path:
        safe = ticker.replace("^", "idx_").replace("/", "_")
        return self.cache_dir / f"{safe}__{lookback_bucket}.parquet"

    @staticmethod
    def _bucket(lookback_days: int) -> str:
        # Coarse cache buckets so we don't churn one file per request.
        for ceiling, label in [(90, "90d"), (180, "180d"), (365, "365d"), (1095, "3y"), (2520, "10y")]:
            if lookback_days <= ceiling:
                return label
        return "max"

    async def _load_close_series(self, ticker: str, lookback_days: int) -> pd.Series | None:
        bucket = self._bucket(lookback_days)
        cache_path = self._cache_path(ticker, bucket)

        # Try cache (fresh for the trading day).
        if cache_path.exists():
            try:
                df = pd.read_parquet(cache_path)
                if not df.empty:
                    age_seconds = (datetime.now(timezone.utc).timestamp() - cache_path.stat().st_mtime)
                    if age_seconds < 6 * 3600:
                        return self._slice_window(df["close"], lookback_days)
            except Exception as exc:  # noqa: BLE001
                log.warning("cache_read_failed", extra={"ticker": ticker, "error": str(exc)})

        # Fetch with bounded retries.
        df = await self._fetch_with_retry(ticker, bucket)
        if df is None or df.empty:
            return None

        async with self._lock:
            try:
                df.to_parquet(cache_path)
            except Exception as exc:  # noqa: BLE001
                log.warning("cache_write_failed", extra={"ticker": ticker, "error": str(exc)})

        return self._slice_window(df["close"], lookback_days)

    @staticmethod
    def _slice_window(series: pd.Series, lookback_days: int) -> pd.Series:
        if series.empty:
            return series
        cutoff = series.index.max() - pd.Timedelta(days=lookback_days)
        return series.loc[series.index >= cutoff]

    async def _fetch_with_retry(self, ticker: str, bucket: str) -> pd.DataFrame | None:
        period_map = {"90d": "3mo", "180d": "6mo", "365d": "1y", "3y": "3y", "10y": "10y", "max": "max"}
        period = period_map.get(bucket, "1y")

        async def _do_fetch() -> pd.DataFrame:
            return await asyncio.to_thread(self._yf_download, ticker, period)

        try:
            async for attempt in AsyncRetrying(
                stop=stop_after_attempt(self._max_retries),
                wait=wait_exponential_jitter(initial=0.5, max=8.0),
                retry=retry_if_exception_type(Exception),
                reraise=True,
            ):
                with attempt:
                    df = await _do_fetch()
                    if df is None or df.empty:
                        raise MarketDataUnavailableError(f"Empty response for {ticker}")
                    return df
        except Exception as exc:  # noqa: BLE001
            log.warning(
                "market_data_fetch_failed",
                extra={"ticker": ticker, "period": period, "error": str(exc)},
            )
            return None
        return None

    @staticmethod
    def _yf_download(ticker: str, period: str) -> pd.DataFrame:
        raw = yf.download(
            ticker,
            period=period,
            interval="1d",
            progress=False,
            auto_adjust=True,
            threads=False,
            group_by="column",
        )
        if raw is None or raw.empty:
            return pd.DataFrame()

        # yfinance 1.x returns a MultiIndex (field, ticker) even for single-ticker
        # requests. Slicing one level can still yield a DataFrame, so we always
        # collapse to a 1-D Series before handing it to pandas.
        close: pd.Series | pd.DataFrame
        if isinstance(raw.columns, pd.MultiIndex):
            level0 = raw.columns.get_level_values(0)
            if "Close" in level0:
                close = raw["Close"]
            elif "Adj Close" in level0:
                close = raw["Adj Close"]
            else:
                close = raw.iloc[:, 0]
        else:
            if "Close" in raw.columns:
                close = raw["Close"]
            elif "Adj Close" in raw.columns:
                close = raw["Adj Close"]
            else:
                close = raw.iloc[:, 0]

        # If we still hold a DataFrame (single-ticker MultiIndex slice), pick its
        # first column. A Series is what `pd.DataFrame({"close": series})` needs.
        if isinstance(close, pd.DataFrame):
            if close.shape[1] == 0:
                return pd.DataFrame()
            close = close.iloc[:, 0]

        df = pd.DataFrame({"close": pd.to_numeric(close, errors="coerce")}).dropna()
        if df.empty:
            return df
        df.index = pd.to_datetime(df.index).tz_localize(None)
        df.index.name = "date"
        return df

    async def prefetch(self, symbols: list[str], lookback_days: int) -> None:
        """Best-effort warmup. Always also prefetch the default benchmark."""
        prefetch_targets = list({*symbols, NIFTY50_TICKER})
        try:
            await self.get_prices(prefetch_targets, lookback_days)
        except MarketDataUnavailableError as exc:
            log.warning("prefetch_partial_failure", extra={"error": exc.message})

    def cache_stats(self) -> dict[str, int]:
        files = list(self.cache_dir.glob("*.parquet"))
        return {"cached_files": len(files)}

    def write_index_marker(self, metadata: dict[str, object]) -> None:
        try:
            self._index_path.write_text(json.dumps(metadata, default=str))
        except Exception as exc:  # noqa: BLE001
            log.warning("index_marker_failed", extra={"error": str(exc)})


_singleton: MarketDataService | None = None


def get_market_data_service() -> MarketDataService:
    global _singleton
    if _singleton is None:
        settings = get_settings()
        _singleton = MarketDataService(
            cache_dir=settings.cache_dir_path,
            max_retries=settings.market_data_max_retries,
        )
    return _singleton
