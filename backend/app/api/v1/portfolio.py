"""Portfolio routes: upload (CSV/XLSX), paste, fetch."""

from __future__ import annotations

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.core.constants import MAX_UPLOAD_BYTES, SUPPORTED_UPLOAD_EXTENSIONS
from app.core.errors import InvalidInputError
from app.core.logging import get_logger
from app.schemas.portfolio import (
    PortfolioPasteRequest,
    PortfolioSnapshot,
    UploadResponse,
)
from app.services.market_data_service import get_market_data_service
from app.services.portfolio_service import get_portfolio_service
from app.services.session_service import get_session_store

log = get_logger(__name__)
router = APIRouter(prefix="/portfolio", tags=["portfolio"])


@router.post("/upload", response_model=UploadResponse)
async def upload_portfolio(file: UploadFile = File(...)) -> UploadResponse:
    if not file.filename:
        raise InvalidInputError("File missing filename")
    suffix = file.filename.rsplit(".", 1)[-1].lower()
    if f".{suffix}" not in SUPPORTED_UPLOAD_EXTENSIONS:
        raise InvalidInputError(f"Unsupported file extension: .{suffix}")

    content = await file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        raise InvalidInputError(f"File too large; max {MAX_UPLOAD_BYTES // 1024} KB")

    service = get_portfolio_service()
    snapshot, warnings = await service.parse_upload(file.filename, content)

    store = get_session_store()
    session = await store.create(snapshot)

    # Warm the price cache (best-effort).
    try:
        await get_market_data_service().prefetch(snapshot.symbols, 365)
    except Exception as exc:  # noqa: BLE001
        log.warning("prefetch_failed", extra={"err_message": str(exc)})

    return UploadResponse(session_id=session.id, portfolio=snapshot, warnings=warnings)


@router.post("/paste", response_model=UploadResponse)
async def paste_portfolio(payload: PortfolioPasteRequest) -> UploadResponse:
    service = get_portfolio_service()
    snapshot, warnings = await service.parse_paste(payload.text)
    store = get_session_store()
    session = await store.create(snapshot)

    try:
        await get_market_data_service().prefetch(snapshot.symbols, 365)
    except Exception as exc:  # noqa: BLE001
        log.warning("prefetch_failed", extra={"err_message": str(exc)})

    return UploadResponse(session_id=session.id, portfolio=snapshot, warnings=warnings)


@router.get("/{session_id}", response_model=PortfolioSnapshot)
async def get_portfolio(session_id: str) -> PortfolioSnapshot:
    store = get_session_store()
    session = await store.get(session_id)
    return session.portfolio


@router.delete("/{session_id}")
async def delete_portfolio(session_id: str) -> dict[str, bool]:
    store = get_session_store()
    await store.delete(session_id)
    return {"ok": True}
