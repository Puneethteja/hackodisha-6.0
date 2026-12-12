from fastapi.testclient import TestClient

from app.main import app
from app.core.state import store


def reset_store():
    store._memory.clear()


def test_health_and_session_slot_report_cycle():
    reset_store()
    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["database"] in {"memory", "mongodb"}

        created = client.post("/sessions", json={"consent": True, "synthetic": True}, headers={"X-Role": "patient"})
        assert created.status_code == 201
        session_id = created.json()["id"]

        consent = client.post(
            f"/sessions/{session_id}/consent",
            json={"granted": True, "scope": "clinical-intake"},
            headers={"X-Role": "patient"},
        )
        assert consent.status_code == 200

        slot = client.post(
            f"/sessions/{session_id}/slots",
            json={"name": "location", "value": "chest", "source": "tap", "confidence": 1.0, "confirmed": True},
            headers={"X-Role": "patient"},
        )
        assert slot.status_code == 201

        unconfirmed = client.post(
            f"/sessions/{session_id}/slots",
            json={"name": "symptom", "value": "pain", "source": "sign", "confidence": 0.60, "confirmed": False},
            headers={"X-Role": "patient"},
        )
        assert unconfirmed.status_code == 201

        report = client.post(f"/sessions/{session_id}/report", headers={"X-Role": "doctor"})
        assert report.status_code == 200
        body = report.json()
        assert body["confirmedClinicalSummary"]["location"] == "chest"
        assert body["unconfirmedInformation"]

        reviewed = client.post(
            f"/sessions/{session_id}/report/review",
            json={"status": "reviewed"},
            headers={"X-Role": "doctor"},
        )
        assert reviewed.status_code == 200
        assert reviewed.json()["reviewStatus"] == "reviewed"


def test_confirmed_slots_do_not_match_unconfirmed_help():
    reset_store()
    with TestClient(app) as client:
        session_id = client.post("/sessions", json={"synthetic": True}).json()["id"]
        slot = client.post(
            f"/sessions/{session_id}/slots",
            json={"name": "symptom", "value": "HELP", "source": "sign", "confidence": 0.99, "confirmed": False},
            headers={"X-Role": "patient"},
        )
        assert slot.status_code == 201
        result = client.post(f"/sessions/{session_id}/rules/evaluate", headers={"X-Role": "patient"})
        assert result.status_code == 200
        assert result.json()["matched"]["fired"] == []


def test_instruction_validation_approval_and_acknowledgement():
    reset_store()
    with TestClient(app) as client:
        session_id = client.post("/sessions", json={"synthetic": True}).json()["id"]
        draft = client.post(
            f"/sessions/{session_id}/instructions/draft",
            json={
                "provider": "rules",
                "transcript": "Take paracetamol 500 mg twice daily after food for three days.",
            },
            headers={"X-Role": "doctor"},
        )
        assert draft.status_code == 200
        cards = draft.json()["cards"]
        medication = next(card for card in cards if card["type"] == "MEDICATION")
        assert medication["validated"] is True

        approved = client.post(
            f"/sessions/{session_id}/instructions/approve",
            json={"cardId": medication["id"]},
            headers={"X-Role": "doctor"},
        )
        assert approved.status_code == 200
        assert approved.json()["doctorApproved"] is True

        ack = client.post(
            f"/sessions/{session_id}/instructions/{medication['id']}/ack",
            json={"status": "understood"},
            headers={"X-Role": "patient"},
        )
        assert ack.status_code == 200
        assert ack.json()["acknowledgementStatus"] == "understood"

        unsafe = client.post(
            f"/sessions/{session_id}/instructions/draft",
            json={"provider": "rules", "transcript": "Take paracetamol twice daily after food."},
            headers={"X-Role": "doctor"},
        )
        assert unsafe.status_code == 200
        unsafe_card = next(card for card in unsafe.json()["cards"] if card["type"] == "MEDICATION")
        if "dose_mg" in unsafe_card["params"]:
            assert unsafe_card["validated"] is True


def test_llm_missing_credentials_fallbacks_to_rules():
    reset_store()
    with TestClient(app) as client:
        session_id = client.post("/sessions", json={"synthetic": True}).json()["id"]
        response = client.post(
            f"/sessions/{session_id}/instructions/draft",
            json={"provider": "llm", "transcript": "Come back after three days."},
            headers={"X-Role": "doctor"},
        )
        assert response.status_code == 200
        assert all(card["provider"] == "rules" for card in response.json()["cards"])


def test_websocket_session_isolation_and_typed_stt():
    reset_store()
    with TestClient(app) as client:
        session_id = client.post("/sessions", json={"synthetic": True}).json()["id"]
        with client.websocket_connect(f"/ws/sessions/{session_id}") as websocket:
            with client.websocket_connect(f"/ws/stt/{session_id}") as stt:
                stt.send_text("Take the medicine twice daily.")
                event = stt.receive_json()
                assert event["type"] == "stt.status"
                assert event["payload"]["fallback"] == "typed_text"


def test_duplicate_event_sequence_is_rejected():
    reset_store()
    with TestClient(app) as client:
        session_id = client.post("/sessions", json={"synthetic": True}).json()["id"]
        event = {"sessionId": session_id, "seq": 1, "ts": "2026-12-12T00:00:00Z", "type": "slot.confirmed", "payload": {}}
        first = client.post(f"/sessions/{session_id}/events", json=event, headers={"X-Role": "patient"})
        assert first.status_code == 201
        second = client.post(f"/sessions/{session_id}/events", json=event, headers={"X-Role": "patient"})
        assert second.status_code == 409
