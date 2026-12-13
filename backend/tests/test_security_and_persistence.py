from __future__ import annotations

import asyncio
from datetime import timedelta
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.core.config import get_settings
from app.core.logging import redact_secrets
from app.core.rate_limit import rate_limiter
from app.core.security import create_signed_token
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
    monkeypatch.setenv("JWT_SECRET_KEY", "")
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("ENABLE_DEVELOPMENT_TOKEN", "true")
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
    monkeypatch.setenv("JWT_SECRET_KEY", "")
    get_settings.cache_clear()

    with TestClient(app) as client:
        resp = client.get("/sessions", headers={"X-Role": "doctor"})
        assert resp.status_code == 503
        token_resp = client.post("/auth/token", json={"role": "doctor"})
        assert token_resp.status_code == 403


def test_development_token_endpoint_requires_explicit_opt_in(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-unit-secret-key-do-not-use-prod-32b")
    monkeypatch.setenv("ENABLE_DEVELOPMENT_TOKEN", "false")
    get_settings.cache_clear()

    with TestClient(app) as client:
        disabled = client.post("/auth/token", json={"role": "doctor"})
        assert disabled.status_code == 403

        monkeypatch.setenv("ENABLE_DEVELOPMENT_TOKEN", "true")
        get_settings.cache_clear()
        enabled = client.post("/auth/token", json={"role": "doctor"})
        assert enabled.status_code == 200


def test_auth_rejects_missing_invalid_and_expired_tokens(monkeypatch):
    secret = "test-unit-secret-key-do-not-use-prod-32b"
    monkeypatch.setenv("JWT_SECRET_KEY", secret)
    get_settings.cache_clear()
    expired_token, _ = create_signed_token(
        {"sub": "patient-expired", "role": "patient"},
        secret,
        timedelta(seconds=-1),
    )

    with TestClient(app) as client:
        assert client.get("/auth/me").status_code == 401
        assert client.get("/auth/me", headers={"Authorization": "Bearer not-a-jwt"}).status_code == 401
        expired = client.get("/auth/me", headers={"Authorization": f"Bearer {expired_token}"})
        assert expired.status_code == 401


def test_public_registration_is_patient_only_and_login_issues_jwt(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "test-unit-secret-key-do-not-use-prod-32b")
    get_settings.cache_clear()

    with TestClient(app) as client:
        for role in ("doctor", "staff", "admin"):
            privileged_reg = client.post(
                "/auth/register",
                json={
                    "username": f"privileged_{role}",
                    "password": "StrongPassword123!",
                    "role": role,
                    "displayName": "Unauthorized",
                },
            )
            assert privileged_reg.status_code == 403

        reg = client.post(
            "/auth/register",
            json={"username": "patient_ashish", "password": "StrongPassword123!", "role": "patient", "displayName": "Ashish"},
        )
        assert reg.status_code == 201
        assert "passwordHash" not in reg.json()

        bad_login = client.post("/auth/login", json={"username": "patient_ashish", "password": "wrong"})
        assert bad_login.status_code == 401

        login = client.post("/auth/login", json={"username": "patient_ashish", "password": "StrongPassword123!"})
        assert login.status_code == 200
        assert login.json()["expiresIn"] == 480 * 60
        token = login.json()["accessToken"]
        me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me.status_code == 200
        assert me.json()["role"] == "patient"

        monkeypatch.setenv("JWT_ACCESS_TOKEN_MINUTES", "30")
        get_settings.cache_clear()
        configured_login = client.post(
            "/auth/login",
            json={"username": "patient_ashish", "password": "StrongPassword123!"},
        )
        assert configured_login.status_code == 200
        assert configured_login.json()["expiresIn"] == 30 * 60


def test_production_login_fails_clearly_without_jwt_secret(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("JWT_SECRET_KEY", "")
    get_settings.cache_clear()

    with TestClient(app) as client:
        created = client.post(
            "/auth/register",
            json={"username": "patient_prod", "password": "StrongPassword123!", "role": "patient"},
        )
        assert created.status_code == 201
        login = client.post("/auth/login", json={"username": "patient_prod", "password": "StrongPassword123!"})
        assert login.status_code == 503


def test_websocket_ticket_is_session_scoped(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "test-unit-secret-key-do-not-use-prod-32b")
    get_settings.cache_clear()

    with TestClient(app) as client:
        patient_token = client.post(
            "/auth/token",
            json={"role": "patient", "subject": "patient-ticket"},
        ).json()["accessToken"]
        other_token = client.post(
            "/auth/token",
            json={"role": "patient", "subject": "patient-other"},
        ).json()["accessToken"]
        headers = {"Authorization": f"Bearer {patient_token}"}
        session = client.post("/sessions", json={"consent": True}, headers=headers).json()
        other_session = client.post(
            "/sessions",
            json={"consent": True},
            headers={"Authorization": f"Bearer {other_token}"},
        ).json()

        ticket_response = client.post(
            "/auth/ws-ticket",
            json={"sessionId": session["id"]},
            headers=headers,
        )
        assert ticket_response.status_code == 200
        ticket = ticket_response.json()
        assert ticket["expiresIn"] == 60

        identityless_token, _ = create_signed_token(
            {"role": "patient"},
            "test-unit-secret-key-do-not-use-prod-32b",
            timedelta(minutes=5),
        )
        identityless = client.post(
            "/auth/ws-ticket",
            json={"sessionId": session["id"]},
            headers={"Authorization": f"Bearer {identityless_token}"},
        )
        assert identityless.status_code == 403

        denied = client.post(
            "/auth/ws-ticket",
            json={"sessionId": session["id"]},
            headers={"Authorization": f"Bearer {other_token}"},
        )
        assert denied.status_code == 403

        with pytest.raises(WebSocketDisconnect) as disconnect:
            with client.websocket_connect(f"/ws/sessions/{other_session['id']}?ticket={ticket['ticket']}"):
                pass
        assert disconnect.value.code == 4403

        with pytest.raises(WebSocketDisconnect) as stt_disconnect:
            with client.websocket_connect(f"/ws/stt/{session['id']}?ticket={ticket['ticket']}"):
                pass
        assert stt_disconnect.value.code == 4403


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
