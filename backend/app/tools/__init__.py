"""Deterministic tool layer.

Importing this package triggers tool self-registration. The LangGraph
executor uses `get_registry()` to dispatch by tool name. The planner uses
`openai_function_schemas()` to advertise tools to the LLM.

Golden Rule: every numeric output the user ever sees is produced inside one of
these tools. The LLM is forbidden from doing arithmetic in `agent/nodes.py`.
"""

from __future__ import annotations

from app.tools import benchmark as _benchmark  # noqa: F401
from app.tools import diversification as _diversification  # noqa: F401
from app.tools import ratios as _ratios  # noqa: F401
from app.tools import returns as _returns  # noqa: F401
from app.tools import risk as _risk  # noqa: F401
from app.tools import simulation as _simulation  # noqa: F401
from app.tools.registry import (
    Tool,
    ToolContext,
    get_registry,
    openai_function_schemas,
    register_tool,
)

__all__ = [
    "Tool",
    "ToolContext",
    "get_registry",
    "openai_function_schemas",
    "register_tool",
]
