"""Structured JSON logging setup.

Every log line is one JSON object so it can be ingested by Datadog / CloudWatch
without further parsing. A request-scoped `request_id` is propagated via a
contextvar so any log emitted during a request carries it automatically.
"""

from __future__ import annotations

import logging
import sys
from contextvars import ContextVar
from typing import Any

from pythonjsonlogger import jsonlogger

from app.core.config import get_settings

_request_id_ctx: ContextVar[str | None] = ContextVar("request_id", default=None)
_session_id_ctx: ContextVar[str | None] = ContextVar("session_id", default=None)


def set_request_id(request_id: str | None) -> None:
    _request_id_ctx.set(request_id)


def get_request_id() -> str | None:
    return _request_id_ctx.get()


def set_session_id(session_id: str | None) -> None:
    _session_id_ctx.set(session_id)


def get_session_id() -> str | None:
    return _session_id_ctx.get()


class _ContextFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = _request_id_ctx.get()
        record.session_id = _session_id_ctx.get()
        return True


class _JsonFormatter(jsonlogger.JsonFormatter):
    def add_fields(
        self,
        log_record: dict[str, Any],
        record: logging.LogRecord,
        message_dict: dict[str, Any],
    ) -> None:
        super().add_fields(log_record, record, message_dict)
        # Assign (not setdefault) — the format string seeds these as None
        # because `level` isn't a real LogRecord attribute (it's `levelname`).
        log_record["level"] = record.levelname
        log_record["logger"] = record.name
        log_record["request_id"] = getattr(record, "request_id", None)
        log_record["session_id"] = getattr(record, "session_id", None)


_CONFIGURED = False


def configure_logging() -> None:
    """Configure root logger exactly once with JSON formatter."""
    global _CONFIGURED
    if _CONFIGURED:
        return

    settings = get_settings()
    root = logging.getLogger()
    root.handlers.clear()

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        _JsonFormatter(
            "%(asctime)s %(level)s %(logger)s %(message)s",
            rename_fields={"asctime": "ts"},
        )
    )
    handler.addFilter(_ContextFilter())
    root.addHandler(handler)
    root.setLevel(settings.log_level.upper())

    for noisy in ("uvicorn", "uvicorn.access", "uvicorn.error", "httpx", "yfinance"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    _CONFIGURED = True


def get_logger(name: str) -> logging.Logger:
    configure_logging()
    return logging.getLogger(name)
