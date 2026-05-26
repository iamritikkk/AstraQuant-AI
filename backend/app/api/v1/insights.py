"""Insights route: proactive rule-based analysis on the loaded portfolio."""

from __future__ import annotations

from fastapi import APIRouter

from app.core.logging import get_logger, set_session_id
from app.schemas.insights import InsightsResponse
from app.services.insights_service import get_insights_service
from app.services.session_service import get_session_store

log = get_logger(__name__)
router = APIRouter(prefix="/insights", tags=["insights"])


@router.get("/{session_id}", response_model=InsightsResponse)
async def get_insights(session_id: str) -> InsightsResponse:
    set_session_id(session_id)
    store = get_session_store()
    session = await store.get(session_id)
    insights = await get_insights_service().compute(session.portfolio)
    return InsightsResponse(session_id=session_id, insights=insights)
