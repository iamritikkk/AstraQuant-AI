"""Proactive insights engine.

Rule-based, deterministic. Recomputed on portfolio upload (caller's choice)
or via the `/insights/{sid}` route. Each rule produces zero or one `Insight`
with a suggested follow-up prompt for the chat UI.
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from app.core.constants import NIFTY50_TICKER
from app.core.logging import get_logger
from app.schemas.insights import Insight
from app.schemas.portfolio import PortfolioSnapshot
from app.services.market_data_service import (
    MarketDataService,
    get_market_data_service,
)
from app.tools._common import (
    annualize_volatility,
    portfolio_returns_series,
)

log = get_logger(__name__)


CONCENTRATION_THRESHOLD = 0.25
SECTOR_THRESHOLD = 0.40
HHI_THRESHOLD = 0.20
BENCHMARK_UNDERPERFORM_THRESHOLD = 0.05
HIGH_VOL_THRESHOLD = 0.30


class InsightsService:
    def __init__(self, market_data: MarketDataService) -> None:
        self.market_data = market_data
        self._sector_map = _load_sector_map()

    async def compute(self, portfolio: PortfolioSnapshot) -> list[Insight]:
        insights: list[Insight] = []

        insights.extend(self._concentration(portfolio))
        insights.extend(self._sector_overexposure(portfolio))
        insights.extend(self._low_diversification(portfolio))

        try:
            insights.extend(await self._benchmark_underperformance(portfolio))
        except Exception as exc:  # noqa: BLE001
            log.warning("benchmark_underperformance_skipped", extra={"err_message": str(exc)})

        try:
            insights.extend(await self._high_volatility(portfolio))
        except Exception as exc:  # noqa: BLE001
            log.warning("high_volatility_skipped", extra={"err_message": str(exc)})

        severity_rank = {"critical": 0, "warning": 1, "info": 2}
        insights.sort(key=lambda i: severity_rank.get(i.severity, 3))
        return insights

    # --- rules ----------------------------------------------------------

    def _concentration(self, p: PortfolioSnapshot) -> list[Insight]:
        big = [h for h in p.holdings if h.weight > CONCENTRATION_THRESHOLD]
        if not big:
            return []
        h = max(big, key=lambda x: x.weight)
        return [
            Insight(
                code="CONCENTRATION_RISK",
                severity="critical" if h.weight > 0.35 else "warning",
                title=f"Heavy concentration in {h.symbol}",
                message=(
                    f"{h.symbol} is {h.weight*100:.1f}% of your portfolio. A single-stock "
                    f"exposure above {CONCENTRATION_THRESHOLD*100:.0f}% materially raises "
                    "idiosyncratic risk."
                ),
                suggested_prompt=f"What happens if I reduce {h.symbol} to 15%?",
                details={"symbol": h.symbol, "weight": h.weight},
            )
        ]

    def _sector_overexposure(self, p: PortfolioSnapshot) -> list[Insight]:
        bucket: dict[str, float] = defaultdict(float)
        syms_by_sector: dict[str, list[str]] = defaultdict(list)
        for h in p.holdings:
            sec = self._sector_map.get(h.symbol, "Unknown")
            bucket[sec] += h.weight
            syms_by_sector[sec].append(h.symbol)
        if not bucket:
            return []
        top_sec, top_w = max(bucket.items(), key=lambda kv: kv[1])
        if top_w < SECTOR_THRESHOLD:
            return []
        return [
            Insight(
                code="SECTOR_OVEREXPOSURE",
                severity="warning" if top_w < 0.55 else "critical",
                title=f"{top_sec} is {top_w*100:.1f}% of your portfolio",
                message=(
                    f"Sector exposure to {top_sec} exceeds the {SECTOR_THRESHOLD*100:.0f}% "
                    "watch threshold. Consider broadening across sectors."
                ),
                suggested_prompt="Show my sector diversification",
                details={"sector": top_sec, "weight": top_w, "symbols": syms_by_sector[top_sec]},
            )
        ]

    def _low_diversification(self, p: PortfolioSnapshot) -> list[Insight]:
        if not p.holdings:
            return []
        hhi = sum(h.weight**2 for h in p.holdings)
        if hhi < HHI_THRESHOLD:
            return []
        return [
            Insight(
                code="LOW_DIVERSIFICATION",
                severity="warning" if hhi < 0.35 else "critical",
                title=f"Concentration index (HHI) is {hhi:.2f}",
                message=(
                    f"Your Herfindahl-Hirschman Index is {hhi:.2f} (threshold "
                    f"{HHI_THRESHOLD:.2f}). The lower this is, the more diversified the "
                    "portfolio. Consider spreading weight across more holdings."
                ),
                suggested_prompt="Show pairwise correlations of my holdings",
                details={"hhi": hhi},
            )
        ]

    async def _benchmark_underperformance(self, p: PortfolioSnapshot) -> list[Insight]:
        prices = await self.market_data.get_prices(p.symbols, 365)
        bench = await self.market_data.get_benchmark_prices(NIFTY50_TICKER, 365)
        if prices.close_prices.empty or bench.empty:
            return []
        port_rets = portfolio_returns_series(prices.close_prices, p.weight_map())
        if port_rets.empty:
            return []
        port_return = float((1.0 + port_rets).prod() - 1.0)
        bench_rets = bench.pct_change(fill_method=None).dropna()
        bench_return = float((1.0 + bench_rets).prod() - 1.0)
        gap = port_return - bench_return
        if gap > -BENCHMARK_UNDERPERFORM_THRESHOLD:
            return []
        return [
            Insight(
                code="BENCHMARK_UNDERPERFORMANCE",
                severity="warning" if gap > -0.10 else "critical",
                title=f"Trailing Nifty 50 by {abs(gap)*100:.1f}% (1Y)",
                message=(
                    f"Your portfolio returned {port_return*100:.1f}% over the last year vs. "
                    f"Nifty 50's {bench_return*100:.1f}%. Lagging the benchmark by more than "
                    f"{BENCHMARK_UNDERPERFORM_THRESHOLD*100:.0f}% is worth a closer look."
                ),
                suggested_prompt="Compare my portfolio with Nifty 50",
                details={"portfolio_return": port_return, "benchmark_return": bench_return},
            )
        ]

    async def _high_volatility(self, p: PortfolioSnapshot) -> list[Insight]:
        prices = await self.market_data.get_prices(p.symbols, 365)
        if prices.close_prices.empty:
            return []
        rets = portfolio_returns_series(prices.close_prices, p.weight_map())
        if rets.empty:
            return []
        vol = annualize_volatility(rets)
        if vol < HIGH_VOL_THRESHOLD:
            return []
        return [
            Insight(
                code="HIGH_VOLATILITY",
                severity="warning" if vol < 0.40 else "critical",
                title=f"Annualized volatility is {vol*100:.1f}%",
                message=(
                    f"Your portfolio's annualized volatility is {vol*100:.1f}%, above the "
                    f"{HIGH_VOL_THRESHOLD*100:.0f}% caution level. Adding lower-volatility "
                    "assets (e.g., large-cap or fixed-income proxies) can dampen swings."
                ),
                suggested_prompt="What if I add 15% Gold ETF?",
                details={"annual_volatility": vol},
            )
        ]


def _load_sector_map() -> dict[str, str]:
    here = Path(__file__).resolve().parent.parent
    return json.loads((here / "data" / "sector_map.json").read_text())["sectors"]


_singleton: InsightsService | None = None


def get_insights_service() -> InsightsService:
    global _singleton
    if _singleton is None:
        _singleton = InsightsService(market_data=get_market_data_service())
    return _singleton
