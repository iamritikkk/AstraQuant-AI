"""Project-wide constants.

These are not user-tunable settings; they encode domain facts about Indian
equity markets (NSE ticker suffix, benchmark identifiers, trading day count,
etc.) and are referenced from tools and services.
"""

from __future__ import annotations

from typing import Final

NSE_SUFFIX: Final[str] = ".NS"
NIFTY50_TICKER: Final[str] = "^NSEI"
NIFTY_NEXT50_TICKER: Final[str] = "^NSMIDCP"
BANKNIFTY_TICKER: Final[str] = "^NSEBANK"
GOLD_ETF_TICKER: Final[str] = "GOLDBEES.NS"

DEFAULT_BENCHMARK: Final[str] = NIFTY50_TICKER

TRADING_DAYS_PER_YEAR: Final[int] = 252
DEFAULT_RISK_FREE_RATE: Final[float] = 0.07

BENCHMARK_ALIASES: Final[dict[str, str]] = {
    "nifty50": NIFTY50_TICKER,
    "nifty 50": NIFTY50_TICKER,
    "nifty": NIFTY50_TICKER,
    "^nsei": NIFTY50_TICKER,
    "niftynext50": NIFTY_NEXT50_TICKER,
    "banknifty": BANKNIFTY_TICKER,
    "bank nifty": BANKNIFTY_TICKER,
}

SUPPORTED_UPLOAD_MIMETYPES: Final[set[str]] = {
    "text/csv",
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/octet-stream",
}

SUPPORTED_UPLOAD_EXTENSIONS: Final[set[str]] = {".csv", ".xlsx", ".xls"}

MAX_UPLOAD_BYTES: Final[int] = 5 * 1024 * 1024
MAX_HOLDINGS: Final[int] = 100
