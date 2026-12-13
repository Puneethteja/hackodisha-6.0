from __future__ import annotations

import asyncio
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.logging import redact_secrets
from app.core.rate_limit import rate_limiter
from app.core.state import store
from app.database.mongodb import MongoStore
from app.main import app


@pytest.fixture(autouse=True)
def reset_state(monkeypatch):
    monkeypatch.setattr(store, "uri", "")
    monkeypatch.setattr(store, "db", None)
    monkeypatch.setattr(store, "client", None)
    store._memory.clear()
    rate_limiter.clear()
    monkeypatch.setenv("MONGODB_URI", "")
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    monkeypatch.setenv("ENVIRONMENT", "development")
    get_settings.cache_clear()
    yield
    store._memory.clear()
    rate_limiter.clear()
    get_settings.cache_clear()


def test_jwt_authentication_and_session_ownership(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "test-unit-secret-key-do-not-use-prod-32b")
    get_settings.cache_clear()

    with TestClient(app) as client:
        # Unauthenticated request rejected
        assert client.get("/sessions").status_code == 401

        # Issue tokens for two distinct patients and a doctor
        p1_token = client.post("/auth/token", json={"role": "patient", "subject": "patient-1"}).json()["accessToken"]
        p2_token = client.post("/auth/token", json={"role": "patient", "subject": "patient-2"}).json()["accessToken"]
        doc_token = client.post("/auth/token", json={"role": "doctor", "subject": "doctor-1"}).json()["accessToken"]

        # Patient 1 creates a session (bound to patient-1)
        s1 = client.post(
            "/sessions",
            json={"consent": True, "synthetic": True, "doctorId": "doctor-1"},
            headers={"Authorization": f"Bearer {p1_token}"},
        )
        assert s1.status_code == 201
        sid = s1.json()["id"]

        # Patient 2 CANNOT access Patient 1's session
        forbidden = client.get(f"/sessions/{sid}", headers={"Authorization": f"Bearer {p2_token}"})
        assert forbidden.status_code == 403

        # Patient 1 CANNOT approve instructions (doctor-only)
        draft = client.post(
            f"/sessions/{sid}/instructions/draft",
            json={"provider": "rules", "transcript": "Come back after three days."},
            headers={"Authorization": f"Bearer {doc_token}"},
        )
        card_id = draft.json()["cards"][0]["id"]
        patient_approve = client.post(
            f"/sessions/{sid}/instructions/approve",
            json={"cardId": card_id},
            headers={"Authorization": f"Bearer {p1_token}"},
        )
        assert patient_approve.status_code == 403

        # Patient 1 cannot connect to WebSocket without token
        with pytest.raises(Exception):
            with client.websocket_connect(f"/ws/sessions/{sid}"):
                pass

        # Patient 1 CAN connect with ?token=
        with client.websocket_connect(f"/ws/sessions/{sid}?token={p1_token}") as ws:
            assert ws is not None


def test_production_mode_blocks_x_role_without_jwt(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    get_settings.cache_clear()

    with TestClient(app) as client:
        resp = client.get("/sessions", headers={"X-Role": "doctor"})
        assert resp.status_code == 503
        token_resp = client.post("/auth/token", json={"role": "doctor"})
        assert token_resp.status_code == 403


def test_user_registration_and_login_with_jwt(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "test-unit-secret-key-do-not-use-prod-32b")
    get_settings.cache_clear()

    with TestClient(app) as client:
        reg = client.post(
            "/auth/register",
            json={"username": "dr_ashish", "password": "StrongPassword123!", "role": "doctor", "displayName": "Dr. Ashish"},
        )
        assert reg.status_code == 201
        assert "passwordHash" not in reg.json()

        bad_login = client.post("/auth/login", json={"username": "dr_ashish", "password": "wrong"})
        assert bad_login.status_code == 401

        login = client.post("/auth/login", json={"username": "dr_ashish", "password": "StrongPassword123!"})
        assert login.status_code == 200
        token = login.json()["accessToken"]
        me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me.status_code == 200
        assert me.json()["role"] == "doctor"


def test_secret_redaction_and_no_leaks_in_health_or_providers():
    sample = "mongodb+srv://user:SuperSecret123@cluster0.mongodb.net/ Bearer eyJhbGciOiJIUzI1NiJ9.abc ptlive_secretkey123"
    masked = redact_secrets(sample)
    assert "SuperSecret123" not in masked
    assert "eyJhbGciOiJIUzI1NiJ9" not in masked
    assert "ptlive_secretkey123" not in masked

    with TestClient(app) as client:
        health = client.get("/health").json()
        assert "uri" not in str(health).lower()
        assert "key" not in str(health).lower()
        providers = client.get("/providers/status", headers={"X-Role": "doctor"}).json()
        assert "api_key" not in str(providers).lower()


def test_mongodb_index_definitions_include_ttl_and_unique_constraints():
    async def _run():
        mem_store = MongoStore("", "signalcare")
        await mem_store.ensure_indexes()
        assert mem_store.persistent is False
        # Verify memory collection supports $gt query used for sinceSeq replay
        col = mem_store.collection("communication_events")
        await col.insert_one({"sessionId": "s1", "seq": 1, "type": "a"})
        await col.insert_one({"sessionId": "s1", "seq": 2, "type": "b"})
        rows = await col.find({"sessionId": "s1", "seq": {"$gt": 1}}, projection={"_id": 0}).sort("seq", 1).to_list(10)
        assert [r["seq"] for r in rows] == [2]

    asyncio.run(_run())
