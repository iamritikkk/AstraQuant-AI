"""Per-tool Input/Output Pydantic models.

These define the strict structural contract that every deterministic tool in
`app.tools.*` accepts and returns. The tool registry uses these to validate
LLM-planned arguments before dispatching.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field

from app.core.constants import (
    DEFAULT_BENCHMARK,
    DEFAULT_RISK_FREE_RATE,
)


# --- common envelope -------------------------------------------------------


class ToolErrorPayload(BaseModel):
    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class ToolMeta(BaseModel):
    computed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    lookback_days: int | None = None
    symbols_used: list[str] = Field(default_factory=list)
    symbols_skipped: list[str] = Field(default_factory=list)


T = TypeVar("T", bound=BaseModel)


class ToolResultEnvelope(BaseModel, Generic[T]):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    tool: str
    ok: bool
    data: T | None = None
    error: ToolErrorPayload | None = None
    meta: ToolMeta = Field(default_factory=ToolMeta)


# --- tool inputs -----------------------------------------------------------


class LookbackInput(BaseModel):
    """Common base for tools that need a price window."""

    lookback_days: int = Field(default=365, ge=30, le=2520)


class CalculateReturnsInput(LookbackInput):
    frequency: Literal["daily", "weekly", "monthly"] = "daily"


class CalculateVolatilityInput(LookbackInput):
    pass


class CalculateSharpeInput(LookbackInput):
    risk_free_rate: float = Field(default=DEFAULT_RISK_FREE_RATE, ge=0.0, le=0.25)


class CalculateMaxDrawdownInput(LookbackInput):
    pass


class CalculateVaRInput(LookbackInput):
    confidence: float = Field(default=0.95, ge=0.80, le=0.999)


class CalculateSectorExposureInput(BaseModel):
    pass


class CalculateCorrelationInput(LookbackInput):
    pass


class BenchmarkComparisonInput(LookbackInput):
    benchmark: str = Field(default=DEFAULT_BENCHMARK)


class SimulateRebalancingInput(BaseModel):
    changes: list["ChangeEntry"] = Field(..., min_length=1)
    lookback_days: int = Field(default=365, ge=30, le=2520)
    risk_free_rate: float = Field(default=DEFAULT_RISK_FREE_RATE, ge=0.0, le=0.25)
    benchmark: str = Field(default=DEFAULT_BENCHMARK)


class ChangeEntry(BaseModel):
    symbol: str = Field(..., min_length=1)
    new_weight: float = Field(..., ge=0.0, le=1.0)


SimulateRebalancingInput.model_rebuild()


# --- tool outputs ----------------------------------------------------------


class ReturnsSeriesPoint(BaseModel):
    date: str
    portfolio_value: float
    daily_return: float | None
    cumulative_return: float


class CalculateReturnsOutput(BaseModel):
    series: list[ReturnsSeriesPoint]
    total_return: float
    annualized_return: float
    frequency: str
    lookback_days: int


class VolatilityContribution(BaseModel):
    symbol: str
    weight: float
    annual_volatility: float
    contribution: float


class CalculateVolatilityOutput(BaseModel):
    annual_volatility: float
    daily_volatility: float
    contributions: list[VolatilityContribution]
    lookback_days: int


class CalculateSharpeOutput(BaseModel):
    sharpe: float
    annual_return: float
    annual_volatility: float
    risk_free_rate: float
    lookback_days: int


class DrawdownSeriesPoint(BaseModel):
    date: str
    portfolio_value: float
    drawdown: float


class CalculateMaxDrawdownOutput(BaseModel):
    max_drawdown: float
    peak_date: str
    trough_date: str
    recovery_date: str | None
    series: list[DrawdownSeriesPoint]
    lookback_days: int


class CalculateVaROutput(BaseModel):
    historical_var: float
    parametric_var: float
    historical_cvar: float
    confidence: float
    lookback_days: int


class SectorWeight(BaseModel):
    sector: str
    weight: float
    symbols: list[str]


class CalculateSectorExposureOutput(BaseModel):
    sectors: list[SectorWeight]
    hhi: float
    top_sector: str
    top_sector_weight: float
    unmapped_symbols: list[str]


class CalculateCorrelationOutput(BaseModel):
    symbols: list[str]
    matrix: list[list[float]]
    average_correlation: float
    lookback_days: int


class BenchmarkSeriesPoint(BaseModel):
    date: str
    portfolio: float
    benchmark: float


class BenchmarkComparisonOutput(BaseModel):
    benchmark_symbol: str
    benchmark_label: str
    portfolio_return: float
    benchmark_return: float
    alpha: float
    beta: float
    tracking_error: float
    information_ratio: float
    series: list[BenchmarkSeriesPoint]
    lookback_days: int


class SimulateRebalancingMetricDelta(BaseModel):
    label: str
    before: float | None
    after: float | None
    delta: float | None


class SimulateRebalancingOutput(BaseModel):
    before_weights: dict[str, float]
    after_weights: dict[str, float]
    sector_before: list[SectorWeight]
    sector_after: list[SectorWeight]
    metrics: list[SimulateRebalancingMetricDelta]
    lookback_days: int


__all__ = [
    "ToolResultEnvelope",
    "ToolErrorPayload",
    "ToolMeta",
    "CalculateReturnsInput",
    "CalculateReturnsOutput",
    "CalculateVolatilityInput",
    "CalculateVolatilityOutput",
    "CalculateSharpeInput",
    "CalculateSharpeOutput",
    "CalculateMaxDrawdownInput",
    "CalculateMaxDrawdownOutput",
    "CalculateVaRInput",
    "CalculateVaROutput",
    "CalculateSectorExposureInput",
    "CalculateSectorExposureOutput",
    "CalculateCorrelationInput",
    "CalculateCorrelationOutput",
    "BenchmarkComparisonInput",
    "BenchmarkComparisonOutput",
    "SimulateRebalancingInput",
    "SimulateRebalancingOutput",
    "SimulateRebalancingMetricDelta",
    "SectorWeight",
    "VolatilityContribution",
    "ChangeEntry",
    "ReturnsSeriesPoint",
    "DrawdownSeriesPoint",
    "BenchmarkSeriesPoint",
]
