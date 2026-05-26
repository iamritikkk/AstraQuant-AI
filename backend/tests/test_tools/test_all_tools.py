"""Smoke tests for every deterministic tool.

Validates input/output Pydantic shapes and that the math is well-formed on
deterministic synthetic prices (no network).
"""

from __future__ import annotations

import asyncio

import pytest

import app.tools  # registers tools  # noqa: F401
from app.schemas.analysis import (
    BenchmarkComparisonInput,
    BenchmarkComparisonOutput,
    CalculateCorrelationInput,
    CalculateCorrelationOutput,
    CalculateMaxDrawdownInput,
    CalculateMaxDrawdownOutput,
    CalculateReturnsInput,
    CalculateReturnsOutput,
    CalculateSectorExposureInput,
    CalculateSectorExposureOutput,
    CalculateSharpeInput,
    CalculateSharpeOutput,
    CalculateVaRInput,
    CalculateVaROutput,
    CalculateVolatilityInput,
    CalculateVolatilityOutput,
    ChangeEntry,
    SimulateRebalancingInput,
    SimulateRebalancingOutput,
)
from app.tools.registry import dispatch, get_registry, openai_function_schemas


def _run(coro):
    return asyncio.new_event_loop().run_until_complete(coro) if False else asyncio.run(coro)


def test_registry_has_all_tools():
    reg = get_registry()
    expected = {
        "calculate_returns",
        "calculate_volatility",
        "calculate_sharpe_ratio",
        "calculate_max_drawdown",
        "calculate_var",
        "calculate_sector_exposure",
        "calculate_correlation_matrix",
        "benchmark_comparison",
        "simulate_rebalancing",
    }
    assert expected.issubset(reg.keys())


def test_openai_schemas_well_formed():
    schemas = openai_function_schemas()
    for s in schemas:
        assert s["type"] == "function"
        f = s["function"]
        assert "name" in f and "description" in f and "parameters" in f
        params = f["parameters"]
        assert params.get("type") == "object"


def test_returns(tool_ctx):
    out = _run(
        dispatch(
            "calculate_returns",
            CalculateReturnsInput(lookback_days=365, frequency="daily").model_dump(),
            tool_ctx,
        )
    )
    assert out.ok
    data = CalculateReturnsOutput.model_validate(out.data.model_dump())
    assert len(data.series) > 30
    assert data.frequency == "daily"


def test_volatility(tool_ctx):
    out = _run(
        dispatch(
            "calculate_volatility",
            CalculateVolatilityInput(lookback_days=365).model_dump(),
            tool_ctx,
        )
    )
    assert out.ok
    data = CalculateVolatilityOutput.model_validate(out.data.model_dump())
    assert data.annual_volatility > 0
    assert len(data.contributions) == 4


def test_sharpe(tool_ctx):
    out = _run(
        dispatch(
            "calculate_sharpe_ratio",
            CalculateSharpeInput(lookback_days=365, risk_free_rate=0.07).model_dump(),
            tool_ctx,
        )
    )
    assert out.ok
    data = CalculateSharpeOutput.model_validate(out.data.model_dump())
    assert data.annual_volatility > 0


def test_drawdown(tool_ctx):
    out = _run(
        dispatch(
            "calculate_max_drawdown",
            CalculateMaxDrawdownInput(lookback_days=365).model_dump(),
            tool_ctx,
        )
    )
    assert out.ok
    data = CalculateMaxDrawdownOutput.model_validate(out.data.model_dump())
    assert data.max_drawdown <= 0
    assert data.peak_date <= data.trough_date


def test_var(tool_ctx):
    out = _run(
        dispatch(
            "calculate_var",
            CalculateVaRInput(lookback_days=365, confidence=0.95).model_dump(),
            tool_ctx,
        )
    )
    assert out.ok
    data = CalculateVaROutput.model_validate(out.data.model_dump())
    assert data.historical_var >= 0
    assert data.parametric_var >= 0


def test_sector_exposure(tool_ctx):
    out = _run(
        dispatch(
            "calculate_sector_exposure",
            CalculateSectorExposureInput().model_dump(),
            tool_ctx,
        )
    )
    assert out.ok
    data = CalculateSectorExposureOutput.model_validate(out.data.model_dump())
    total = sum(s.weight for s in data.sectors)
    assert abs(total - 1.0) < 1e-6
    assert 0 < data.hhi <= 1
    assert data.top_sector in {"Energy", "IT", "Financial Services"}


def test_correlation(tool_ctx):
    out = _run(
        dispatch(
            "calculate_correlation_matrix",
            CalculateCorrelationInput(lookback_days=365).model_dump(),
            tool_ctx,
        )
    )
    assert out.ok
    data = CalculateCorrelationOutput.model_validate(out.data.model_dump())
    assert len(data.matrix) == len(data.symbols) == 4
    for row in data.matrix:
        assert len(row) == 4


def test_benchmark(tool_ctx):
    out = _run(
        dispatch(
            "benchmark_comparison",
            BenchmarkComparisonInput(benchmark="^NSEI", lookback_days=365).model_dump(),
            tool_ctx,
        )
    )
    assert out.ok
    data = BenchmarkComparisonOutput.model_validate(out.data.model_dump())
    assert data.benchmark_symbol == "^NSEI"
    assert len(data.series) > 30
    assert isinstance(data.alpha, float)
    assert isinstance(data.beta, float)


def test_simulate(tool_ctx):
    out = _run(
        dispatch(
            "simulate_rebalancing",
            SimulateRebalancingInput(
                changes=[ChangeEntry(symbol="RELIANCE", new_weight=0.10)],
                lookback_days=365,
            ).model_dump(),
            tool_ctx,
        )
    )
    assert out.ok
    data = SimulateRebalancingOutput.model_validate(out.data.model_dump())
    assert abs(sum(data.after_weights.values()) - 1.0) < 1e-6
    assert len(data.metrics) == 5
    sharpe_delta = next(m for m in data.metrics if m.label == "Sharpe ratio")
    assert sharpe_delta.before is not None and sharpe_delta.after is not None


def test_invalid_input_envelope(tool_ctx):
    out = _run(dispatch("calculate_sharpe_ratio", {"lookback_days": "ten"}, tool_ctx))
    assert out.ok is False
    assert out.error.code == "INVALID_INPUT"
