"""Diversification tools: sector exposure and correlation matrix."""

from __future__ import annotations

from collections import defaultdict

import numpy as np

from app.core.errors import ComputationError
from app.schemas.analysis import (
    CalculateCorrelationInput,
    CalculateCorrelationOutput,
    CalculateSectorExposureInput,
    CalculateSectorExposureOutput,
    SectorWeight,
)
from app.tools._common import ensure_min_observations, load_portfolio_prices
from app.tools.registry import Tool, ToolContext, register_tool


@register_tool
class CalculateSectorExposure(Tool):
    name = "calculate_sector_exposure"
    description = (
        "Aggregate portfolio weights by GICS-style sector to show concentration. Computes "
        "Herfindahl-Hirschman Index (HHI) over sector weights and identifies the top sector. "
        "Use when the user asks about diversification, sectors, concentration, or pie chart."
    )
    InputModel = CalculateSectorExposureInput
    OutputModel = CalculateSectorExposureOutput

    async def run(
        self, ctx: ToolContext, payload: CalculateSectorExposureInput
    ) -> CalculateSectorExposureOutput:
        bucket: dict[str, float] = defaultdict(float)
        symbols_by_sector: dict[str, list[str]] = defaultdict(list)
        unmapped: list[str] = []

        for h in ctx.portfolio.holdings:
            sector = ctx.sector_map.get(h.symbol)
            if sector is None:
                unmapped.append(h.symbol)
                sector = "Unknown"
            bucket[sector] += h.weight
            symbols_by_sector[sector].append(h.symbol)

        slices = sorted(
            (
                SectorWeight(
                    sector=sec,
                    weight=float(w),
                    symbols=sorted(symbols_by_sector[sec]),
                )
                for sec, w in bucket.items()
            ),
            key=lambda s: s.weight,
            reverse=True,
        )

        hhi = float(sum(s.weight**2 for s in slices))
        top = slices[0] if slices else None
        if top is None:
            raise ComputationError("Could not derive sector exposure")

        return CalculateSectorExposureOutput(
            sectors=slices,
            hhi=hhi,
            top_sector=top.sector,
            top_sector_weight=top.weight,
            unmapped_symbols=unmapped,
        )


@register_tool
class CalculateCorrelationMatrix(Tool):
    name = "calculate_correlation_matrix"
    description = (
        "Compute the pairwise Pearson correlation matrix of the portfolio holdings' daily returns. "
        "Also returns the average off-diagonal correlation as a quick diversification metric. "
        "Use when the user asks about correlation, how holdings move together, or wants a heatmap."
    )
    InputModel = CalculateCorrelationInput
    OutputModel = CalculateCorrelationOutput

    async def run(
        self, ctx: ToolContext, payload: CalculateCorrelationInput
    ) -> CalculateCorrelationOutput:
        prices = await load_portfolio_prices(ctx.portfolio, ctx.market_data, payload.lookback_days)
        cols = list(prices.close_prices.columns)
        if len(cols) < 2:
            raise ComputationError("Correlation requires at least 2 holdings with price data")

        daily = prices.close_prices[cols].pct_change(fill_method=None).dropna()
        ensure_min_observations(daily, 30, "correlation matrix")

        corr = daily.corr().fillna(0.0)
        matrix = corr.values.tolist()

        n = len(cols)
        if n > 1:
            off = corr.values[np.triu_indices(n, k=1)]
            avg = float(np.mean(off))
        else:
            avg = 0.0

        return CalculateCorrelationOutput(
            symbols=cols,
            matrix=matrix,
            average_correlation=avg,
            lookback_days=payload.lookback_days,
        )
