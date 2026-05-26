"""End-to-end route tests via FastAPI TestClient.

We stub out the LLM-driven agent nodes so the suite never makes a network call.
The deterministic tool layer, services, and routes still execute for real.
"""

from __future__ import annotations

import asyncio
import io
from unittest.mock import patch

import pandas as pd
import pytest
from fastapi.testclient import TestClient

import app.tools  # registers tools  # noqa: F401
from app.main import create_app
from app.services.market_data_service import MarketDataService, PriceFetchResult
from app.services.portfolio_service import get_portfolio_service
from app.services.market_data_service import get_market_data_service
from tests.conftest import FakeMarketData


@pytest.fixture(autouse=True)
def patch_market_data(fake_prices):
    fake = FakeMarketData(fake_prices)

    def _factory():
        return fake

    with patch("app.services.market_data_service.get_market_data_service", side_effect=_factory):
        # Some modules captured the singleton at import; rebind globals via the function module.
        from app.services import market_data_service as md_mod

        original = md_mod._singleton
        md_mod._singleton = fake
        yield
        md_mod._singleton = original


@pytest.fixture(autouse=True)
def stub_agent_nodes(monkeypatch):
    """Bypass OpenAI by hard-coding the agent's LLM-driven nodes."""

    async def _intent(state):
        msg = (state.get("user_message") or "").lower()
        if "diversif" in msg or "sector" in msg:
            return {"intent": "diversification"}
        if "risk" in msg or "volatil" in msg:
            return {"intent": "risk_summary"}
        return {"intent": "qa"}

    async def _plan(state):
        intent = state.get("intent")
        calls = []
        if intent == "diversification":
            calls.append({"name": "calculate_sector_exposure", "arguments": {}, "call_id": None})
        elif intent == "risk_summary":
            calls.append({"name": "calculate_volatility", "arguments": {"lookback_days": 365}, "call_id": None})
            calls.append({"name": "calculate_sharpe_ratio", "arguments": {"lookback_days": 365}, "call_id": None})
        return {"planned_tool_calls": calls}

    async def _synth(state):
        return {"assistant_message": "Stubbed assistant reply."}

    monkeypatch.setattr("app.agent.nodes.intent_classifier_node", _intent)
    monkeypatch.setattr("app.agent.nodes.tool_planner_node", _plan)
    monkeypatch.setattr("app.agent.nodes.response_synthesizer_node", _synth)
    monkeypatch.setattr("app.agent.graph.intent_classifier_node", _intent)
    monkeypatch.setattr("app.agent.graph.tool_planner_node", _plan)
    monkeypatch.setattr("app.agent.graph.response_synthesizer_node", _synth)


@pytest.fixture
def client():
    app = create_app()
    with TestClient(app) as c:
        yield c


def _upload_csv(client) -> str:
    csv_bytes = (
        "Symbol,Weight\n"
        "RELIANCE,0.30\n"
        "TCS,0.25\n"
        "HDFCBANK,0.25\n"
        "INFY,0.20\n"
    ).encode()
    files = {"file": ("portfolio.csv", csv_bytes, "text/csv")}
    resp = client.post("/api/v1/portfolio/upload", files=files)
    assert resp.status_code == 200, resp.text
    return resp.json()["session_id"]


def test_health(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    assert r.json()["ok"] is True


def test_upload_and_get(client):
    sid = _upload_csv(client)
    r = client.get(f"/api/v1/portfolio/{sid}")
    assert r.status_code == 200
    p = r.json()
    assert len(p["holdings"]) == 4


def test_chat_round_trip(client):
    sid = _upload_csv(client)
    r = client.post("/api/v1/chat", json={"session_id": sid, "message": "What is my diversification?"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["session_id"] == sid
    assert body["assistant_message"]
    assert body["canvas_payload"]["type"] == "sector"
    assert body["meta"]["tool_calls"] >= 1


def test_chat_risk_summary(client):
    sid = _upload_csv(client)
    r = client.post("/api/v1/chat", json={"session_id": sid, "message": "Show me portfolio risk"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["canvas_payload"]["type"] in {"risk_summary", "volatility"}


def test_simulate_route(client):
    sid = _upload_csv(client)
    r = client.post(
        "/api/v1/analysis/simulate/run",
        json={
            "session_id": sid,
            "changes": [{"symbol": "RELIANCE", "new_weight": 0.10}],
        },
    )
    assert r.status_code == 200, r.text
    env = r.json()
    assert env["ok"] is True
    assert "after_weights" in env["data"]


def test_direct_tool_route(client):
    sid = _upload_csv(client)
    r = client.post(
        "/api/v1/analysis/calculate_sector_exposure",
        json={"session_id": sid},
    )
    assert r.status_code == 200, r.text
    env = r.json()
    assert env["ok"] is True
    assert env["data"]["top_sector"] in {"Energy", "IT", "Financial Services"}


def test_insights_route(client):
    sid = _upload_csv(client)
    r = client.get(f"/api/v1/insights/{sid}")
    assert r.status_code == 200
    payload = r.json()
    assert payload["session_id"] == sid
    assert isinstance(payload["insights"], list)
    codes = {i["code"] for i in payload["insights"]}
    assert codes  # at least one rule should fire for this portfolio


def test_invalid_session(client):
    r = client.get("/api/v1/portfolio/does-not-exist")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "SESSION_NOT_FOUND"
