"""CanvasPayload discriminated union.

The agent's `canvas_resolver` produces one `CanvasPayload`; the frontend
switches its `DynamicCanvas` on the `type` field to pick the right widget.

Each variant carries the minimal numeric payload needed to render. Adding a
new chart is one new variant + one new widget on the frontend.
"""

from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field


class RiskSummaryData(BaseModel):
    annual_return: float | None = None
    annual_volatility: float | None = None
    sharpe_ratio: float | None = None
    max_drawdown: float | None = None
    var_95: float | None = None
    var_99: float | None = None
    lookback_days: int
    symbols_used: list[str]


class DrawdownPoint(BaseModel):
    date: str
    drawdown: float
    portfolio_value: float


class DrawdownData(BaseModel):
    max_drawdown: float
    peak_date: str
    trough_date: str
    recovery_date: str | None = None
    series: list[DrawdownPoint]
    lookback_days: int


class SectorSlice(BaseModel):
    sector: str
    weight: float
    symbols: list[str]


class SectorData(BaseModel):
    slices: list[SectorSlice]
    hhi: float = Field(..., description="Herfindahl-Hirschman Index over sector weights")
    top_sector: str
    top_sector_weight: float


class CorrelationData(BaseModel):
    symbols: list[str]
    matrix: list[list[float]]
    lookback_days: int
    average_correlation: float


class BenchmarkPoint(BaseModel):
    date: str
    portfolio: float
    benchmark: float


class BenchmarkData(BaseModel):
    benchmark_symbol: str
    benchmark_label: str
    lookback_days: int
    portfolio_return: float
    benchmark_return: float
    alpha: float
    beta: float
    tracking_error: float
    series: list[BenchmarkPoint]


class HoldingsRow(BaseModel):
    symbol: str
    name: str | None
    sector: str | None
    weight: float
    quantity: float | None


class HoldingsData(BaseModel):
    rows: list[HoldingsRow]
    total_holdings: int


class WhatIfDelta(BaseModel):
    label: str
    before: float | None
    after: float | None
    delta: float | None


class WhatIfData(BaseModel):
    description: str | None
    before_weights: dict[str, float]
    after_weights: dict[str, float]
    metrics: list[WhatIfDelta]
    sector_before: list[SectorSlice]
    sector_after: list[SectorSlice]


class _RiskSummary(BaseModel):
    type: Literal["risk_summary"] = "risk_summary"
    data: RiskSummaryData


class _Drawdown(BaseModel):
    type: Literal["drawdown"] = "drawdown"
    data: DrawdownData


class _Sector(BaseModel):
    type: Literal["sector"] = "sector"
    data: SectorData


class _Correlation(BaseModel):
    type: Literal["correlation"] = "correlation"
    data: CorrelationData


class _Benchmark(BaseModel):
    type: Literal["benchmark"] = "benchmark"
    data: BenchmarkData


class _Holdings(BaseModel):
    type: Literal["holdings"] = "holdings"
    data: HoldingsData


class _WhatIf(BaseModel):
    type: Literal["what_if"] = "what_if"
    data: WhatIfData


CanvasPayload = Annotated[
    Union[_RiskSummary, _Drawdown, _Sector, _Correlation, _Benchmark, _Holdings, _WhatIf],
    Field(discriminator="type"),
]


__all__ = [
    "CanvasPayload",
    "RiskSummaryData",
    "DrawdownData",
    "DrawdownPoint",
    "SectorData",
    "SectorSlice",
    "CorrelationData",
    "BenchmarkData",
    "BenchmarkPoint",
    "HoldingsData",
    "HoldingsRow",
    "WhatIfData",
    "WhatIfDelta",
]
