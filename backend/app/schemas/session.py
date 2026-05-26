"""Session aggregate model used by the SessionStore."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.chat import ChatTurn
from app.schemas.portfolio import PortfolioSnapshot


class Session(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    id: str
    created_at: datetime
    last_accessed_at: datetime
    portfolio: PortfolioSnapshot
    chat_history: list[ChatTurn] = Field(default_factory=list)
    last_insights: list[dict[str, Any]] = Field(default_factory=list)
