"""Portfolio ingestion: parse CSV/XLSX/text and build a `PortfolioSnapshot`.

Accepted column shapes (case-insensitive, order-agnostic):
- Symbol + Quantity                  -> weights derived from latest close
- Symbol + Weight (or Weight %)      -> weights normalized to sum to 1.0
- Symbol + Quantity + Price          -> weights derived from quantity * price

The text-paste flow accepts the same columns separated by commas, tabs, or
multiple spaces; one position per line. Symbols are upper-cased, the `.NS`
suffix is stripped if present, and validated against the curated universe.
"""

from __future__ import annotations

import io
import json
from io import BytesIO, StringIO
from pathlib import Path

import pandas as pd

from app.core.constants import MAX_HOLDINGS, NSE_SUFFIX
from app.core.errors import (
    InvalidInputError,
    PortfolioParseError,
    SymbolValidationError,
)
from app.core.logging import get_logger
from app.schemas.portfolio import Holding, PortfolioSnapshot, PortfolioWarning
from app.services.market_data_service import MarketDataService

log = get_logger(__name__)


_SYMBOL_ALIASES = {"ticker", "symbol", "scrip", "scripcode", "stock"}
_QUANTITY_ALIASES = {"quantity", "qty", "units", "shares"}
_WEIGHT_ALIASES = {"weight", "weight%", "weight_pct", "weightage", "allocation", "alloc"}
_PRICE_ALIASES = {"price", "avg_price", "avgprice", "cost", "buyprice"}


def _load_universe() -> tuple[set[str], dict[str, str]]:
    here = Path(__file__).resolve().parent.parent
    universe = json.loads((here / "data" / "nse_universe.json").read_text())
    sectors = json.loads((here / "data" / "sector_map.json").read_text())["sectors"]
    allowed: set[str] = set(universe["nifty50"]) | set(universe["etfs"])
    return allowed, sectors


class PortfolioService:
    def __init__(self, market_data: MarketDataService) -> None:
        self.market_data = market_data
        self._allowed_symbols, self._sector_map = _load_universe()

    # ------- public API -------

    async def parse_upload(self, filename: str, content: bytes) -> tuple[PortfolioSnapshot, list[PortfolioWarning]]:
        suffix = Path(filename).suffix.lower()
        if suffix == ".csv":
            df = self._read_csv_bytes(content)
        elif suffix in (".xlsx", ".xls"):
            df = self._read_excel_bytes(content)
        else:
            raise PortfolioParseError(f"Unsupported file type: {suffix}")
        return await self._build_snapshot(df, source="upload")

    async def parse_paste(self, text: str) -> tuple[PortfolioSnapshot, list[PortfolioWarning]]:
        text = text.strip()
        if not text:
            raise InvalidInputError("Empty portfolio text")
        df = self._read_paste_text(text)
        return await self._build_snapshot(df, source="paste")

    # ------- internal -------

    @staticmethod
    def _read_csv_bytes(content: bytes) -> pd.DataFrame:
        try:
            return pd.read_csv(BytesIO(content))
        except Exception as exc:  # noqa: BLE001
            raise PortfolioParseError(f"Could not parse CSV: {exc}") from exc

    @staticmethod
    def _read_excel_bytes(content: bytes) -> pd.DataFrame:
        try:
            return pd.read_excel(BytesIO(content))
        except Exception as exc:  # noqa: BLE001
            raise PortfolioParseError(f"Could not parse Excel: {exc}") from exc

    @staticmethod
    def _read_paste_text(text: str) -> pd.DataFrame:
        # Try common delimiters in order: tab, comma, multi-space.
        for sep in ["\t", ",", r"\s+"]:
            try:
                df = pd.read_csv(StringIO(text), sep=sep, engine="python")
                if df.shape[1] >= 2:
                    return df
            except Exception:
                continue
        # Last resort: assume "SYMBOL QTY" rows.
        rows = []
        for raw in text.splitlines():
            parts = [p for p in raw.replace(",", " ").split() if p]
            if len(parts) >= 2:
                rows.append(parts[:3])
        if not rows:
            raise PortfolioParseError("Could not parse pasted portfolio text")
        cols = ["Symbol", "Quantity", "Price"][: len(rows[0])]
        return pd.DataFrame(rows, columns=cols)

    async def _build_snapshot(
        self,
        df: pd.DataFrame,
        *,
        source: str,
    ) -> tuple[PortfolioSnapshot, list[PortfolioWarning]]:
        if df is None or df.empty:
            raise PortfolioParseError("Portfolio file appears to be empty")

        df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
        col_map = self._resolve_columns(df.columns)

        if "symbol" not in col_map:
            raise PortfolioParseError("Could not find a Symbol/Ticker column")

        symbols = self._normalize_symbols(df[col_map["symbol"]])
        unique = []
        seen: set[str] = set()
        for s in symbols:
            if s and s not in seen:
                seen.add(s)
                unique.append(s)
        if len(unique) > MAX_HOLDINGS:
            raise InvalidInputError(f"Portfolio exceeds maximum of {MAX_HOLDINGS} holdings")

        invalid = [s for s in unique if s not in self._allowed_symbols]
        if invalid and len(invalid) == len(unique):
            raise SymbolValidationError(
                "None of the supplied symbols are in the supported NSE universe",
                details={"invalid_symbols": invalid},
            )

        valid_symbols = [s for s in unique if s in self._allowed_symbols]
        warnings: list[PortfolioWarning] = []
        if invalid:
            warnings.append(
                PortfolioWarning(
                    code="UNKNOWN_SYMBOLS",
                    message=f"Skipped {len(invalid)} unsupported symbols",
                    details={"symbols": invalid},
                )
            )

        weights = await self._derive_weights(df, col_map, valid_symbols)

        # Build holdings, picking quantity where available.
        sym_to_qty = self._series_for(df, col_map.get("quantity"))
        sym_to_qty_map: dict[str, float | None] = {}
        if sym_to_qty is not None:
            normalized = self._normalize_symbols(df[col_map["symbol"]])
            for sym, qty in zip(normalized, sym_to_qty):
                if sym and sym in valid_symbols and qty is not None:
                    sym_to_qty_map.setdefault(sym, float(qty))

        holdings = []
        for sym in valid_symbols:
            holdings.append(
                Holding(
                    symbol=sym,
                    quantity=sym_to_qty_map.get(sym),
                    weight=round(weights[sym], 8),
                    sector=self._sector_map.get(sym),
                    name=None,
                )
            )

        # Normalize to exactly 1.0 to satisfy schema validator.
        total = sum(h.weight for h in holdings)
        if total <= 0:
            raise PortfolioParseError("Could not derive positive weights")
        holdings = [
            Holding(
                symbol=h.symbol,
                quantity=h.quantity,
                weight=round(h.weight / total, 8),
                sector=h.sector,
                name=h.name,
            )
            for h in holdings
        ]
        # Adjust rounding drift onto the largest position.
        drift = 1.0 - sum(h.weight for h in holdings)
        if abs(drift) > 1e-9:
            largest = max(range(len(holdings)), key=lambda i: holdings[i].weight)
            biggest = holdings[largest]
            holdings[largest] = Holding(
                symbol=biggest.symbol,
                quantity=biggest.quantity,
                weight=round(biggest.weight + drift, 8),
                sector=biggest.sector,
                name=biggest.name,
            )

        snapshot = PortfolioSnapshot(holdings=holdings, source=source)
        return snapshot, warnings

    def _resolve_columns(self, cols: list[str]) -> dict[str, str]:
        out: dict[str, str] = {}
        for c in cols:
            if c in _SYMBOL_ALIASES:
                out["symbol"] = c
            elif c in _QUANTITY_ALIASES:
                out["quantity"] = c
            elif c in _WEIGHT_ALIASES:
                out["weight"] = c
            elif c in _PRICE_ALIASES:
                out["price"] = c
        return out

    @staticmethod
    def _normalize_symbols(series: pd.Series) -> list[str]:
        out = []
        for raw in series.astype(str).tolist():
            s = raw.strip().upper()
            if not s or s == "NAN":
                out.append("")
                continue
            if s.endswith(NSE_SUFFIX):
                s = s[: -len(NSE_SUFFIX)]
            out.append(s)
        return out

    @staticmethod
    def _series_for(df: pd.DataFrame, col: str | None) -> list[float] | None:
        if col is None or col not in df.columns:
            return None
        out = []
        for v in df[col].tolist():
            try:
                out.append(float(v))
            except (TypeError, ValueError):
                out.append(None)
        return out

    async def _derive_weights(
        self,
        df: pd.DataFrame,
        col_map: dict[str, str],
        valid_symbols: list[str],
    ) -> dict[str, float]:
        normalized_symbols = self._normalize_symbols(df[col_map["symbol"]])

        # Explicit weight column wins.
        if "weight" in col_map:
            raw = self._series_for(df, col_map["weight"]) or []
            weights: dict[str, float] = {}
            for sym, w in zip(normalized_symbols, raw):
                if sym in valid_symbols and w is not None and w > 0:
                    weights[sym] = float(w)
            if weights:
                total = sum(weights.values())
                return {s: weights.get(s, 0.0) / total for s in valid_symbols}

        # Else: quantity (* price if given), derive weights from value.
        if "quantity" in col_map:
            qty = self._series_for(df, col_map["quantity"]) or []
            price = self._series_for(df, col_map.get("price"))
            sym_value: dict[str, float] = {}

            if price is None or any(p is None for p in price):
                # Need latest close prices.
                latest = await self._fetch_latest_closes(valid_symbols)
                for sym, q in zip(normalized_symbols, qty):
                    if sym in valid_symbols and q is not None and q > 0:
                        px = latest.get(sym)
                        if px is None or px <= 0:
                            continue
                        sym_value[sym] = sym_value.get(sym, 0.0) + float(q) * float(px)
            else:
                for sym, q, p in zip(normalized_symbols, qty, price):
                    if sym in valid_symbols and q is not None and p is not None and q > 0 and p > 0:
                        sym_value[sym] = sym_value.get(sym, 0.0) + float(q) * float(p)

            if not sym_value:
                raise PortfolioParseError("Could not derive weights from quantities")
            total = sum(sym_value.values())
            return {s: sym_value.get(s, 0.0) / total for s in valid_symbols}

        raise PortfolioParseError("Provide either a Weight column or a Quantity column")

    async def _fetch_latest_closes(self, symbols: list[str]) -> dict[str, float]:
        result = await self.market_data.get_prices(symbols, lookback_days=90)
        latest = result.close_prices.tail(1)
        if latest.empty:
            return {}
        return {col: float(latest[col].iloc[0]) for col in latest.columns}


_singleton: PortfolioService | None = None


def get_portfolio_service() -> PortfolioService:
    global _singleton
    if _singleton is None:
        from app.services.market_data_service import get_market_data_service

        _singleton = PortfolioService(market_data=get_market_data_service())
    return _singleton


_ = io  # keep typing import quiet
