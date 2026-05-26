"""Proactive insights schema."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


InsightSeverity = Literal["info", "warning", "critical"]
InsightCode = Literal[
    "CONCENTRATION_RISK",
    "SECTOR_OVEREXPOSURE",
    "LOW_DIVERSIFICATION",
    "BENCHMARK_UNDERPERFORMANCE",
    "HIGH_VOLATILITY",
]


class Insight(BaseModel):
    code: InsightCode
    severity: InsightSeverity
    title: str
    message: str
    suggested_prompt: str
    details: dict[str, float | str | list[str]] = Field(default_factory=dict)


class InsightsResponse(BaseModel):
    session_id: str
    insights: list[Insight] = Field(default_factory=list)
