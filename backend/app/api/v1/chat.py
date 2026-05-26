"""Chat route: single JSON turn through the LangGraph agent."""

from __future__ import annotations

from fastapi import APIRouter

from app.core.logging import get_logger, set_session_id
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.chat_service import get_chat_service

log = get_logger(__name__)
router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    set_session_id(request.session_id)
    log.info("chat_request", extra={"len_message": len(request.message)})
    response = await get_chat_service().handle(request)
    log.info(
        "chat_response",
        extra={
            "latency_ms": response.meta.latency_ms,
            "tool_calls": response.meta.tool_calls,
            "intent": response.meta.intent,
            "canvas_type": response.canvas_payload.type if response.canvas_payload else None,
        },
    )
    return response
