from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.rate_limit import rate_limiter
from app.core.state import store
from app.integrations.adaption.provider import AdaptionProvider
from app.integrations.featherless.provider import FeatherlessProvider
from app.integrations.gnani.provider import GnaniProvider
from app.main import app


@pytest.fixture(autouse=True)
def clean_env_and_store(monkeypatch):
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


def test_flow_a_patient_intake_end_to_end():
    with TestClient(app) as client:
        # 1. Create session
        created = client.post("/sessions", json={"consent": False, "synthetic": True}, headers={"X-Role": "patient"})
        assert created.status_code == 201
        session = created.json()
        session_id = session["id"]
        assert session["status"] == "created"

        # 2. Record explicit consent
        consent = client.post(
            f"/sessions/{session_id}/consent",
            json={"granted": True, "scope": "clinical-intake"},
            headers={"X-Role": "patient"},
        )
        assert consent.status_code == 200
        assert consent.json()["status"] == "intake"
        assert consent.json()["consent"]["granted"] is True

        status_resp = client.get(f"/sessions/{session_id}/status", headers={"X-Role": "patient"})
        assert status_resp.status_code == 200
        assert status_resp.json()["status"] == "intake"

        # 3. Add unconfirmed recognition slot + confirmed slot
        unconfirmed_slot = client.post(
            f"/sessions/{session_id}/slots",
            json={"name": "symptom", "value": "FEVER", "source": "sign", "confidence": 0.72, "confirmed": False},
            headers={"X-Role": "patient"},
        ).json()
        assert unconfirmed_slot["confirmed"] is False

        confirmed_symptom = client.post(
            f"/sessions/{session_id}/slots",
            json={"name": "symptom", "value": "PAIN", "source": "sign", "confidence": 0.94, "confirmed": False},
            headers={"X-Role": "patient"},
        ).json()
        confirm_resp = client.post(
            f"/sessions/{session_id}/slots/{confirmed_symptom['id']}/confirm",
            json={"confirmed": True},
            headers={"X-Role": "patient"},
        )
        assert confirm_resp.status_code == 200
        assert confirm_resp.json()["confirmed"] is True

        client.post(
            f"/sessions/{session_id}/slots",
            json={"name": "location", "value": "stomach", "source": "tap", "confidence": 1.0, "confirmed": True},
            headers={"X-Role": "patient"},
        )
        client.post(
            f"/sessions/{session_id}/slots",
            json={"name": "severity", "value": 4, "source": "tap", "confidence": 1.0, "confirmed": True},
            headers={"X-Role": "patient"},
        )

        # 4. Generate report and verify WS event + confirmed-only separation
        with client.websocket_connect(f"/ws/sessions/{session_id}") as ws:
            report_resp = client.post(f"/sessions/{session_id}/report", headers={"X-Role": "doctor"})
            assert report_resp.status_code == 200
            report = report_resp.json()
            ws_event = ws.receive_json()
            assert ws_event["sessionId"] == session_id
            assert ws_event["type"] == "report.generated"
            assert ws_event["payload"]["reportId"] == report["id"]

        summary = report["confirmedClinicalSummary"]
        assert len(summary["symptoms"]) == 1
        assert summary["symptoms"][0]["value"] == "PAIN"
        assert summary["location"] == "stomach"
        assert summary["severity"] == 4
        assert len(report["unconfirmedInformation"]) == 1
        assert report["unconfirmedInformation"][0]["value"] == "FEVER"
        assert "Duration" in report["pendingQuestions"]
        assert "Onset (sudden or gradual)" in report["pendingQuestions"]
        assert report["emergencyFlags"]["matchedRuleIds"] == ["R6"]
        assert report["emergencyFlags"]["severity"] == "amber"

        # 5. Doctor retrieves, reviews, adds note, and requests readout
        fetched = client.get(f"/sessions/{session_id}/report", headers={"X-Role": "doctor"})
        assert fetched.status_code == 200
        assert fetched.json()["id"] == report["id"]

        reviewed = client.post(
            f"/sessions/{session_id}/report/review",
            json={"status": "reviewed"},
            headers={"X-Role": "doctor"},
        )
        assert reviewed.status_code == 200
        assert reviewed.json()["reviewStatus"] == "reviewed"

        readout = client.post(f"/sessions/{session_id}/report/readout", headers={"X-Role": "doctor"})
        assert readout.status_code == 200
        assert "PAIN" in readout.json()["text"]
        assert readout.json()["synthetic"] is True

        note = client.post(
            f"/sessions/{session_id}/notes",
            json={"content": "Patient confirmed abdominal pain severity 4."},
            headers={"X-Role": "doctor"},
        )
        assert note.status_code == 201
        notes_list = client.get(f"/sessions/{session_id}/notes", headers={"X-Role": "doctor"})
        assert len(notes_list.json()["notes"]) == 1

        # 6. Slot deletion + closed session enforcement
        del_resp = client.delete(
            f"/sessions/{session_id}/slots/{unconfirmed_slot['id']}",
            headers={"X-Role": "patient"},
        )
        assert del_resp.status_code == 200

        close_resp = client.post(f"/sessions/{session_id}/close", headers={"X-Role": "doctor"})
        assert close_resp.status_code == 200
        assert close_resp.json()["status"] == "closed"

        blocked_slot = client.post(
            f"/sessions/{session_id}/slots",
            json={"name": "duration", "value": "2 days", "source": "tap", "confidence": 1.0, "confirmed": True},
            headers={"X-Role": "patient"},
        )
        assert blocked_slot.status_code == 409


def test_flow_b_emergency_alert_persistence_dedup_ws_and_ack():
    with TestClient(app) as client:
        session_id = client.post("/sessions", json={"consent": True, "synthetic": True}, headers={"X-Role": "patient"}).json()["id"]

        with client.websocket_connect(f"/ws/sessions/{session_id}") as ws:
            slot_resp = client.post(
                f"/sessions/{session_id}/slots",
                json={"name": "symptom", "value": "BREATHLESS", "source": "sign", "confidence": 0.96, "confirmed": True},
                headers={"X-Role": "patient"},
            )
            assert slot_resp.status_code == 201
            # Expect slot.confirmed followed by emergency.alert
            ev1 = ws.receive_json()
            ev2 = ws.receive_json()
            assert {ev1["type"], ev2["type"]} == {"slot.confirmed", "emergency.alert"}
            alert_ev = ev2 if ev2["type"] == "emergency.alert" else ev1
            assert alert_ev["payload"]["ruleId"] == "R3"
            assert alert_ev["payload"]["level"] == "red"

        # Re-evaluating must not duplicate alerts
        re_eval = client.post(f"/sessions/{session_id}/rules/evaluate", headers={"X-Role": "doctor"})
        assert re_eval.status_code == 200
        assert re_eval.json()["newAlerts"] == []
        assert re_eval.json()["matched"]["fired"] == ["R3"]

        alerts = client.get(f"/sessions/{session_id}/alerts", headers={"X-Role": "doctor"}).json()["alerts"]
        assert len(alerts) == 1
        assert alerts[0]["ruleId"] == "R3"
        assert alerts[0]["status"] == "open"
        assert alerts[0]["clinicianReviewed"] is False

        ack = client.post(
            f"/sessions/{session_id}/alerts/{alerts[0]['id']}/ack",
            json={"status": "acknowledged", "note": "Triage nurse notified"},
            headers={"X-Role": "doctor"},
        )
        assert ack.status_code == 200
        assert ack.json()["status"] == "acknowledged"
        assert len(ack.json()["auditHistory"]) == 2


def test_flow_c_instructions_parser_mocked_llm_validator_approval_and_ack(monkeypatch):
    with TestClient(app) as client:
        session_id = client.post("/sessions", json={"consent": True, "synthetic": True}, headers={"X-Role": "patient"}).json()["id"]

        # 1. Verify parser handles Devanagari numerals & does not emit spurious FOLLOW_UP on medication duration
        med_draft = client.post(
            f"/sessions/{session_id}/instructions/draft",
            json={"provider": "rules", "transcript": "दिन में २ बार ५०० mg दवाई ३ दिन तक लें।"},
            headers={"X-Role": "doctor"},
        )
        assert med_draft.status_code == 200
        cards = med_draft.json()["cards"]
        assert [c["type"] for c in cards] == ["MEDICATION"]
        assert cards[0]["params"]["per_day"] == 2
        assert cards[0]["params"]["dose_mg"] == 500
        assert cards[0]["params"]["days"] == 3
        assert cards[0]["validated"] is True
        assert cards[0]["verify_manually"] is False

        # 2. Mock Featherless LLM returning an UNSUPPORTED hallucinated drug -> validator MUST reject & block approval
        async def mock_hallucinated_llm(self, transcript, context=None):
            return {
                "cards": [
                    {
                        "type": "MEDICATION",
                        "params": {"drug": "amoxicillin", "dose_mg": 500, "per_day": 2},
                        "sourceSpan": transcript,
                    }
                ],
                "provider": "llm",
                "real_provider_response": True,
            }

        monkeypatch.setattr(FeatherlessProvider, "draft_cards", mock_hallucinated_llm)
        unsafe_draft = client.post(
            f"/sessions/{session_id}/instructions/draft",
            json={"provider": "llm", "transcript": "Take paracetamol 500 mg twice daily after food."},
            headers={"X-Role": "doctor"},
        )
        assert unsafe_draft.status_code == 200
        assert unsafe_draft.json()["validated"] is False
        assert unsafe_draft.json()["verify_manually"] is True
        bad_card = unsafe_draft.json()["cards"][0]
        assert bad_card["validated"] is False
        assert "drug absent from transcript" in bad_card["validationReasons"]

        # Approval of invalid card MUST fail with 422
        bad_approve = client.post(
            f"/sessions/{session_id}/instructions/approve",
            json={"cardId": bad_card["id"]},
            headers={"X-Role": "doctor"},
        )
        assert bad_approve.status_code == 422

        # 3. Approve valid card + patient acknowledges ("repeat" then "understood") + WS delivery check
        valid_card = cards[0]
        with client.websocket_connect(f"/ws/sessions/{session_id}") as ws:
            approved = client.post(
                f"/sessions/{session_id}/instructions/approve",
                json={"cardId": valid_card["id"]},
                headers={"X-Role": "doctor"},
            )
            assert approved.status_code == 200
            assert approved.json()["doctorApproved"] is True
            ws_ev = ws.receive_json()
            assert ws_ev["type"] == "instruction.approved"

            repeat_ack = client.post(
                f"/sessions/{session_id}/instructions/{valid_card['id']}/ack",
                json={"status": "repeat"},
                headers={"X-Role": "patient"},
            )
            assert repeat_ack.status_code == 200
            assert repeat_ack.json()["deliveryStatus"] == "pending_repeat"
            ack_ev = ws.receive_json()
            assert ack_ev["type"] == "instruction.acknowledged"
            assert ack_ev["payload"]["status"] == "repeat"


def test_flow_d_speech_proxy_mocked_gnani_and_ws_replay(monkeypatch):
    with TestClient(app) as client:
        session_id = client.post("/sessions", json={"consent": True, "synthetic": True}, headers={"X-Role": "patient"}).json()["id"]

        # Typed HTTP transcript fallback
        typed = client.post(
            f"/sessions/{session_id}/speech/transcript",
            json={"text": "Take paracetamol twice daily.", "language": "en-IN"},
            headers={"X-Role": "doctor"},
        )
        assert typed.status_code in {200, 201}
        assert typed.json()["event"]["seq"] == 1

        # Mocked Gnani audio transcription over /ws/stt/{session_id}
        async def mock_gnani_transcribe(self, sid, audio, *, language_code=None):
            return {
                "sessionId": sid,
                "text": "Come back after three days.",
                "language": "en-IN",
                "confidence": 0.91,
                "provider": "gnani",
                "status": "real_provider_response",
            }

        monkeypatch.setattr(GnaniProvider, "transcribe_chunk", mock_gnani_transcribe)
        with client.websocket_connect(f"/ws/stt/{session_id}") as stt_ws:
            stt_ws.send_bytes(b"\x00\x01" * 160)
            stt_ev = stt_ws.receive_json()
            assert stt_ev["type"] == "stt.final"
            assert stt_ev["seq"] == 2
            assert stt_ev["payload"]["provider"] == "gnani"

        # Verify WS reconnection replay with ?sinceSeq=1 returns seq 2 only
        with client.websocket_connect(f"/ws/sessions/{session_id}?sinceSeq=1") as replay_ws:
            replayed = replay_ws.receive_json()
            assert replayed["seq"] == 2
            assert replayed["payload"]["text"] == "Come back after three days."


def test_flow_e_persistence_across_app_restart_and_ttl_expiry():
    # Create data in first TestClient lifespan
    with TestClient(app) as client:
        session_id = client.post("/sessions", json={"consent": True, "synthetic": True}, headers={"X-Role": "patient"}).json()["id"]
        client.post(
            f"/sessions/{session_id}/slots",
            json={"name": "symptom", "value": "HELP", "source": "tap", "confidence": 1.0, "confirmed": True},
            headers={"X-Role": "patient"},
        )
        client.post(f"/sessions/{session_id}/report", headers={"X-Role": "doctor"})

    # Simulate backend restart (new TestClient lifespan against same store)
    with TestClient(app) as restarted_client:
        fetched_session = restarted_client.get(f"/sessions/{session_id}", headers={"X-Role": "doctor"})
        assert fetched_session.status_code == 200
        fetched_slots = restarted_client.get(f"/sessions/{session_id}/slots", headers={"X-Role": "doctor"})
        assert len(fetched_slots.json()["slots"]) == 1
        fetched_report = restarted_client.get(f"/sessions/{session_id}/report", headers={"X-Role": "doctor"})
        assert fetched_report.status_code == 200
        assert fetched_report.json()["emergencyFlags"]["matchedRuleIds"] == ["R1"]
        fetched_alerts = restarted_client.get(f"/sessions/{session_id}/alerts", headers={"X-Role": "doctor"})
        assert len(fetched_alerts.json()["alerts"]) == 1

    # Simulate 24h TTL expiration
    for row in store.collection("sessions").rows:
        if row["id"] == session_id:
            row["expiresAt"] = datetime.now(timezone.utc) - timedelta(seconds=10)

    with TestClient(app) as expired_client:
        assert expired_client.get(f"/sessions/{session_id}", headers={"X-Role": "doctor"}).status_code == 404


def test_adaption_regression_and_held_out_protection():
    provider = AdaptionProvider("", "")
    summary = provider.run_parser_regression()
    assert summary["synthetic"] is True
    assert summary["totalRows"] == 172
    assert summary["typeMatches"] > 0

    held_out = Path(__file__).resolve().parents[2] / "data" / "parser_test_30.json"
    with pytest.raises(ValueError, match="H2 violation"):
        provider.load_synthetic_corpus(held_out)
