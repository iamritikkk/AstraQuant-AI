"""Application error hierarchy.

A single base `AppError` lets a FastAPI exception handler map every internal
failure to a stable HTTP response shape. No silent failures: every catch site
that does not re-raise must either log + wrap into an `AppError` or escalate.
"""

from __future__ import annotations

from enum import Enum
from typing import Any


class ErrorCode(str, Enum):
    INVALID_INPUT = "INVALID_INPUT"
    NOT_FOUND = "NOT_FOUND"
    SESSION_NOT_FOUND = "SESSION_NOT_FOUND"
    PORTFOLIO_PARSE_ERROR = "PORTFOLIO_PARSE_ERROR"
    SYMBOL_VALIDATION_ERROR = "SYMBOL_VALIDATION_ERROR"
    MARKET_DATA_UNAVAILABLE = "MARKET_DATA_UNAVAILABLE"
    COMPUTATION_ERROR = "COMPUTATION_ERROR"
    TOOL_NOT_FOUND = "TOOL_NOT_FOUND"
    AGENT_ERROR = "AGENT_ERROR"
    LLM_ERROR = "LLM_ERROR"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class AppError(Exception):
    """Base class for every domain error raised by the backend."""

    status_code: int = 500
    code: ErrorCode = ErrorCode.INTERNAL_ERROR

    def __init__(
        self,
        message: str,
        *,
        code: ErrorCode | None = None,
        status_code: int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code
        self.details = details or {}

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code.value,
            "message": self.message,
            "details": self.details,
        }


class InvalidInputError(AppError):
    status_code = 400
    code = ErrorCode.INVALID_INPUT


class NotFoundError(AppError):
    status_code = 404
    code = ErrorCode.NOT_FOUND


class SessionNotFoundError(AppError):
    status_code = 404
    code = ErrorCode.SESSION_NOT_FOUND


class PortfolioParseError(AppError):
    status_code = 400
    code = ErrorCode.PORTFOLIO_PARSE_ERROR


class SymbolValidationError(AppError):
    status_code = 400
    code = ErrorCode.SYMBOL_VALIDATION_ERROR


class MarketDataUnavailableError(AppError):
    status_code = 503
    code = ErrorCode.MARKET_DATA_UNAVAILABLE


class ComputationError(AppError):
    status_code = 500
    code = ErrorCode.COMPUTATION_ERROR


class ToolNotFoundError(AppError):
    status_code = 404
    code = ErrorCode.TOOL_NOT_FOUND


class AgentError(AppError):
    status_code = 500
    code = ErrorCode.AGENT_ERROR


class LLMError(AppError):
    status_code = 502
    code = ErrorCode.LLM_ERROR
