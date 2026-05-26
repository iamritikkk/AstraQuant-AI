"""Tool registry — the LLM's only interface to numerical computation.

Each tool:
- declares a unique `name`, human-readable `description`,
- defines `InputModel` and `OutputModel` Pydantic classes,
- implements `async def run(ctx, payload)`.

The registry exposes:
- `register_tool(cls)` decorator for self-registration,
- `dispatch(name, raw_input, ctx)` which validates and runs the tool inside a
  `ToolResultEnvelope`,
- `openai_function_schemas()` for the planner LLM's function-calling input.

Tools are stateless aside from the `ToolContext` passed at run time.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any, ClassVar

from pydantic import BaseModel, ValidationError

from app.core.errors import (
    ComputationError,
    InvalidInputError,
    ToolNotFoundError,
)
from app.core.logging import get_logger
from app.schemas.analysis import ToolErrorPayload, ToolMeta, ToolResultEnvelope
from app.schemas.portfolio import PortfolioSnapshot
from app.services.market_data_service import MarketDataService

log = get_logger(__name__)


@dataclass
class ToolContext:
    """Per-invocation context for a tool.

    Holds the immutable portfolio snapshot, the market data service, and a
    sector map used by sector/diversification tools.
    """

    portfolio: PortfolioSnapshot
    market_data: MarketDataService
    sector_map: dict[str, str]


class Tool:
    """Base class for every deterministic tool. Subclasses are auto-registered."""

    name: ClassVar[str] = ""
    description: ClassVar[str] = ""
    InputModel: ClassVar[type[BaseModel]]
    OutputModel: ClassVar[type[BaseModel]]

    async def run(self, ctx: ToolContext, payload: BaseModel) -> BaseModel:
        raise NotImplementedError


_REGISTRY: dict[str, Tool] = {}


def register_tool(cls: type[Tool]) -> type[Tool]:
    """Class decorator: instantiate once and register under `cls.name`."""
    if not cls.name:
        raise RuntimeError(f"Tool {cls.__name__} is missing `name`")
    instance = cls()
    _REGISTRY[cls.name] = instance
    return cls


def get_registry() -> dict[str, Tool]:
    return dict(_REGISTRY)


def get_tool(name: str) -> Tool:
    if name not in _REGISTRY:
        raise ToolNotFoundError(f"Unknown tool: {name}")
    return _REGISTRY[name]


def openai_function_schemas() -> list[dict[str, Any]]:
    """Return tool specs in the OpenAI function-calling format.

    OpenAI's `tools` array entries look like:
        { "type": "function", "function": {name, description, parameters} }
    where `parameters` is a JSON Schema. We derive that from the Pydantic
    `InputModel`.
    """
    out: list[dict[str, Any]] = []
    for tool in _REGISTRY.values():
        schema = tool.InputModel.model_json_schema()
        schema.pop("title", None)
        out.append(
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description.strip(),
                    "parameters": schema,
                },
            }
        )
    return out


def _validate_input(tool: Tool, raw: dict[str, Any]) -> BaseModel:
    try:
        return tool.InputModel.model_validate(raw)
    except ValidationError as exc:
        raise InvalidInputError(
            f"Invalid input for tool {tool.name}: {exc.errors()}",
            details={"errors": exc.errors()},
        ) from exc


async def dispatch(name: str, raw_input: dict[str, Any], ctx: ToolContext) -> ToolResultEnvelope:
    """Validate input, run the tool, capture errors into the envelope.

    The envelope is the only structure the agent layer ever inspects.
    """
    started = time.perf_counter()
    tool = get_tool(name)
    log.info("tool_dispatch", extra={"tool": name, "input": _safe_input(raw_input)})

    try:
        payload = _validate_input(tool, raw_input or {})
        result = await tool.run(ctx, payload)
    except (InvalidInputError, ComputationError) as exc:
        log.warning("tool_failed", extra={"tool": name, "code": exc.code.value, "err_message": exc.message})
        return ToolResultEnvelope(
            tool=name,
            ok=False,
            error=ToolErrorPayload(code=exc.code.value, message=exc.message, details=exc.details),
            meta=ToolMeta(symbols_used=ctx.portfolio.symbols),
        )
    except Exception as exc:  # noqa: BLE001 - surface unknown errors as COMPUTATION_ERROR
        log.exception("tool_unexpected_error", extra={"tool": name, "error": str(exc)})
        return ToolResultEnvelope(
            tool=name,
            ok=False,
            error=ToolErrorPayload(
                code="COMPUTATION_ERROR",
                message=f"Unexpected error in {name}",
                details={"error": str(exc)},
            ),
            meta=ToolMeta(symbols_used=ctx.portfolio.symbols),
        )

    latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
    log.info("tool_ok", extra={"tool": name, "latency_ms": latency_ms})

    meta = ToolMeta(symbols_used=ctx.portfolio.symbols)
    return ToolResultEnvelope(tool=name, ok=True, data=result, meta=meta)


def _safe_input(raw: dict[str, Any]) -> dict[str, Any]:
    try:
        return json.loads(json.dumps(raw, default=str))[:1000] if False else raw  # noqa: F823
    except Exception:
        return {"_unserializable": True}


__all__ = [
    "Tool",
    "ToolContext",
    "register_tool",
    "get_registry",
    "get_tool",
    "openai_function_schemas",
    "dispatch",
]
