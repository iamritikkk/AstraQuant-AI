"""Liveness / readiness probe."""

from __future__ import annotations

from fastapi import APIRouter

from app import __version__
from app.core.config import get_settings

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> dict[str, object]:
    settings = get_settings()
    return {
        "ok": True,
        "name": settings.app_name,
        "version": __version__,
        "env": settings.app_env,
    }
