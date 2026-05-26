"""Portfolio-related Pydantic models.

A `Holding` is one position; a `PortfolioSnapshot` is the immutable picture of
the portfolio at a point in time. All quantitative tools accept a
`PortfolioSnapshot` and never mutate it.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Holding(BaseModel):
    model_config = ConfigDict(frozen=True)

    symbol: str = Field(..., description="NSE ticker including the .NS suffix, uppercase")
    quantity: float | None = Field(default=None, ge=0)
    weight: float = Field(..., ge=0.0, le=1.0, description="Fractional weight 0..1")
    sector: str | None = None
    name: str | None = None

    @field_validator("symbol")
    @classmethod
    def _normalize_symbol(cls, v: str) -> str:
        return v.strip().upper()


class PortfolioSnapshot(BaseModel):
    model_config = ConfigDict(frozen=False)

    holdings: list[Holding]
    base_currency: Literal["INR"] = "INR"
    source: Literal["upload", "paste", "simulation"] = "upload"
    captured_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @model_validator(mode="after")
    def _validate(self) -> "PortfolioSnapshot":
        if not self.holdings:
            raise ValueError("Portfolio must contain at least one holding")
        total = sum(h.weight for h in self.holdings)
        if not 0.99 <= total <= 1.01:
            raise ValueError(f"Portfolio weights must sum to ~1.0, got {total:.4f}")
        symbols = [h.symbol for h in self.holdings]
        if len(set(symbols)) != len(symbols):
            raise ValueError("Duplicate symbols in portfolio")
        return self

    @property
    def symbols(self) -> list[str]:
        return [h.symbol for h in self.holdings]

    def weight_map(self) -> dict[str, float]:
        return {h.symbol: h.weight for h in self.holdings}


class PortfolioWarning(BaseModel):
    code: str
    message: str
    details: dict[str, object] = Field(default_factory=dict)


class UploadResponse(BaseModel):
    session_id: str
    portfolio: PortfolioSnapshot
    warnings: list[PortfolioWarning] = Field(default_factory=list)


class PortfolioPasteRequest(BaseModel):
    text: str = Field(..., min_length=1)


class HoldingChange(BaseModel):
    """One delta entry for a what-if simulation."""

    symbol: str
    new_weight: float = Field(..., ge=0.0, le=1.0)

    @field_validator("symbol")
    @classmethod
    def _norm(cls, v: str) -> str:
        return v.strip().upper()


class SimulateRequest(BaseModel):
    session_id: str
    changes: list[HoldingChange] = Field(..., min_length=1)
    description: str | None = None
