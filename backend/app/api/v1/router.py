"""v1 API router aggregator. Individual route modules are imported and mounted here."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import analysis, chat, health, insights, portfolio

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(portfolio.router)
api_router.include_router(chat.router)
api_router.include_router(analysis.router)
api_router.include_router(insights.router)
