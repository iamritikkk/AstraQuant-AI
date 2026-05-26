"""Session store interface + in-memory implementation with TTL eviction.

The store keeps per-session portfolio snapshots and chat history. A background
janitor task evicts sessions whose `last_accessed_at` is older than the TTL.
The `SessionStore` Protocol exists so we can swap in Redis/SQLite later without
touching business logic.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone
from functools import lru_cache
from typing import Protocol, runtime_checkable

from app.core.config import get_settings
from app.core.errors import SessionNotFoundError
from app.core.logging import get_logger
from app.schemas.portfolio import PortfolioSnapshot
from app.schemas.chat import ChatTurn
from app.schemas.session import Session

log = get_logger(__name__)


@runtime_checkable
class SessionStore(Protocol):
    async def start(self) -> None: ...
    async def stop(self) -> None: ...
    async def create(self, snapshot: PortfolioSnapshot) -> Session: ...
    async def get(self, session_id: str) -> Session: ...
    async def append_turn(self, session_id: str, turn: ChatTurn) -> Session: ...
    async def update_portfolio(self, session_id: str, snapshot: PortfolioSnapshot) -> Session: ...
    async def delete(self, session_id: str) -> None: ...
    async def stats(self) -> dict[str, int]: ...


class InMemorySessionStore:
    """In-process session store guarded by a single asyncio.Lock.

    Suitable for a single-process MVP. The `SessionStore` Protocol above lets
    us drop in a Redis or SQLite implementation without altering callers.
    """

    def __init__(self, ttl_seconds: int, janitor_interval_seconds: int) -> None:
        self._sessions: dict[str, Session] = {}
        self._lock = asyncio.Lock()
        self._ttl = ttl_seconds
        self._janitor_interval = janitor_interval_seconds
        self._janitor_task: asyncio.Task[None] | None = None
        self._stopping = asyncio.Event()

    async def start(self) -> None:
        if self._janitor_task is not None:
            return
        self._stopping.clear()
        self._janitor_task = asyncio.create_task(self._janitor_loop(), name="session-janitor")
        log.info("session_store_started", extra={"ttl_seconds": self._ttl})

    async def stop(self) -> None:
        self._stopping.set()
        task = self._janitor_task
        self._janitor_task = None
        if task is not None:
            task.cancel()
            try:
                await task
            except (asyncio.CancelledError, Exception):  # noqa: BLE001 - shutdown noise tolerated
                pass

    async def _janitor_loop(self) -> None:
        try:
            while not self._stopping.is_set():
                try:
                    await asyncio.wait_for(self._stopping.wait(), timeout=self._janitor_interval)
                except asyncio.TimeoutError:
                    pass
                await self._evict_expired()
        except asyncio.CancelledError:
            raise

    async def _evict_expired(self) -> None:
        now = datetime.now(timezone.utc)
        async with self._lock:
            expired = [
                sid
                for sid, sess in self._sessions.items()
                if (now - sess.last_accessed_at).total_seconds() > self._ttl
            ]
            for sid in expired:
                self._sessions.pop(sid, None)
        if expired:
            log.info("session_evicted", extra={"count": len(expired)})

    async def create(self, snapshot: PortfolioSnapshot) -> Session:
        now = datetime.now(timezone.utc)
        sid = uuid.uuid4().hex
        session = Session(
            id=sid,
            created_at=now,
            last_accessed_at=now,
            portfolio=snapshot,
            chat_history=[],
        )
        async with self._lock:
            self._sessions[sid] = session
        log.info("session_created", extra={"session_id": sid, "holdings": len(snapshot.holdings)})
        return session

    async def get(self, session_id: str) -> Session:
        async with self._lock:
            sess = self._sessions.get(session_id)
            if sess is None:
                raise SessionNotFoundError(f"Session {session_id} not found")
            sess.last_accessed_at = datetime.now(timezone.utc)
            return sess

    async def append_turn(self, session_id: str, turn: ChatTurn) -> Session:
        async with self._lock:
            sess = self._sessions.get(session_id)
            if sess is None:
                raise SessionNotFoundError(f"Session {session_id} not found")
            sess.chat_history.append(turn)
            sess.last_accessed_at = datetime.now(timezone.utc)
            return sess

    async def update_portfolio(self, session_id: str, snapshot: PortfolioSnapshot) -> Session:
        async with self._lock:
            sess = self._sessions.get(session_id)
            if sess is None:
                raise SessionNotFoundError(f"Session {session_id} not found")
            sess.portfolio = snapshot
            sess.last_accessed_at = datetime.now(timezone.utc)
            return sess

    async def delete(self, session_id: str) -> None:
        async with self._lock:
            self._sessions.pop(session_id, None)

    async def stats(self) -> dict[str, int]:
        async with self._lock:
            return {"active_sessions": len(self._sessions)}


@lru_cache(maxsize=1)
def get_session_store() -> InMemorySessionStore:
    settings = get_settings()
    return InMemorySessionStore(
        ttl_seconds=settings.session_ttl_seconds,
        janitor_interval_seconds=settings.session_janitor_interval_seconds,
    )
