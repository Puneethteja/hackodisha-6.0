from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from app.core.exceptions import SignalCareError
from app.models.documents import ensure_utc, ttl_expiry
from app.repositories import ReportRepository, SlotRepository
from app.services.alert_service import AlertService
from app.services.audit_service import AuditService
from app.services.event_service import EventService
from app.services.rule_engine import RuleEngine, build_session_state
from app.services.session_service import SessionService


CORE_INTAKE_FIELDS = [
    ("symptom", "Primary symptom"),
    ("location", "Pain or symptom location"),
    ("severity", "Severity (1-5)"),
    ("duration", "Duration"),
    ("onset", "Onset (sudden or gradual)"),
]


class ReportBuilder:
    @staticmethod
    def build(session: dict[str, Any], slots: list[dict[str, Any]], rule_result: dict[str, Any]) -> dict[str, Any]:
        confirmed = [slot for slot in slots if slot.get("confirmed") is True]
        unconfirmed = [slot for slot in slots if slot.get("confirmed") is not True]

        symptoms = [slot for slot in confirmed if slot.get("name") in {"symptom", "sign"}]
        location = next((s["value"] for s in confirmed if s["name"] == "location"), None)
        severity = next((s["value"] for s in confirmed if s["name"] == "severity"), None)
        duration = next((s["value"] for s in confirmed if s["name"] == "duration"), None)
        onset = next((s["value"] for s in confirmed if s["name"] == "onset"), None)
        associated = [s for s in confirmed if s["name"] == "associated_symptom"]
        history = [s for s in confirmed if s["name"] in {"history", "allergy", "medication"}]

        present_names = {s.get("name") for s in confirmed}
        if symptoms:
            present_names.add("symptom")
        pending_questions = [label for field, label in CORE_INTAKE_FIELDS if field not in present_names]

        confirmed_summary = {
            "symptoms": symptoms,
            "location": location,
            "severity": severity,
            "duration": duration,
            "onset": onset,
            "associatedSymptoms": associated,
            "history": history,
        }
        return {
            "sessionId": session["id"],
            "patientId": session.get("patientId"),
            "confirmedClinicalSummary": confirmed_summary,
            "unconfirmedInformation": unconfirmed,
            "communicationProvenance": [
                {
                    "name": slot["name"],
                    "source": slot["source"],
                    "confidence": slot.get("confidence"),
                    "ts": slot["ts"],
                }
                for slot in confirmed
            ],
            "emergencyFlags": {
                "matchedRuleIds": rule_result["fired"],
                "severity": rule_result["level"],
                "rulesVersion": rule_result["version"],
                "clinicianReviewed": rule_result["clinicianReviewed"],
                "draftNotice": "Draft rules pending clinician review",
            },
            "pendingQuestions": pending_questions,
            "missingInformation": pending_questions,
            "reviewStatus": "draft",
            "disclaimer": "Clinical intake aid, not a medical diagnosis.",
        }


class ReportService:
    def __init__(self, store, engine: RuleEngine | None = None):
        self.store = store
        self.engine = engine or RuleEngine()
        self.repo = ReportRepository(store)
        self.slot_repo = SlotRepository(store)
        self.sessions = SessionService(store)
        self.alerts = AlertService(store, self.engine)
        self.events = EventService(store)
        self.audit = AuditService(store)

    async def generate(
        self,
        session_id: str,
        *,
        actor_role: str = "doctor",
        actor_id: str | None = None,
    ) -> dict[str, Any]:
        session = await self.sessions.require_active(session_id, allow_closed=True)
        slots = await self.slot_repo.get_by_session(session_id, sort_by="ts", direction=1, limit=1000)
        alert_eval = await self.alerts.evaluate_and_persist(session, slots, actor_role=actor_role, actor_id=actor_id)
        rule_result = alert_eval["matched"]

        now = datetime.now(timezone.utc)
        expires_at = ensure_utc(session.get("expiresAt")) or ttl_expiry(24, now)
        report = ReportBuilder.build(session, slots, rule_result)
        report.update(
            {
                "id": str(uuid4()),
                "sessionId": session_id,
                "timestamp": now.isoformat(),
                "expiresAt": expires_at,
            }
        )
        created = await self.repo.create(report)
        created.pop("expiresAt", None)

        await self.events.publish_server_event(
            session_id,
            "report.generated",
            {"reportId": created["id"], "severity": rule_result["level"]},
            expires_at=expires_at,
        )
        await self.audit.record(
            action="report.generated",
            resource_type="clinical_report",
            resource_id=created["id"],
            session_id=session_id,
            actor_role=actor_role,
            actor_id=actor_id,
            details={"matchedRules": rule_result["fired"], "confirmedCount": len(created["communicationProvenance"])},
        )
        return created

    async def get_latest(self, session_id: str) -> dict[str, Any]:
        await self.sessions.require_active(session_id, allow_closed=True)
        report = await self.repo.get_latest_by_session(session_id)
        if not report:
            raise SignalCareError(404, "REPORT_NOT_FOUND", "Report not found")
        return report

    async def review(
        self,
        session_id: str,
        status: str,
        *,
        actor_role: str = "doctor",
        actor_id: str | None = None,
    ) -> dict[str, Any]:
        await self.sessions.require_active(session_id, allow_closed=True)
        report = await self.repo.get_latest_by_session(session_id)
        if not report:
            raise SignalCareError(404, "REPORT_NOT_FOUND", "Report not found")
        now = datetime.now(timezone.utc).isoformat()
        updated = await self.repo.update(
            report["id"],
            {"reviewStatus": status, "reviewedAt": now, "reviewedBy": actor_id or actor_role},
        )
        await self.audit.record(
            action="report.reviewed",
            resource_type="clinical_report",
            resource_id=report["id"],
            session_id=session_id,
            actor_role=actor_role,
            actor_id=actor_id,
            details={"status": status},
        )
        await self.events.publish_server_event(
            session_id,
            "report.reviewed",
            {"reportId": report["id"], "reviewStatus": status},
        )
        return updated or report

    async def readout(self, session_id: str) -> dict[str, Any]:
        session = await self.sessions.require_active(session_id, allow_closed=True)
        report = await self.repo.get_latest_by_session(session_id)
        if not report:
            raise SignalCareError(404, "REPORT_NOT_FOUND", "Report not found")
        summary = report.get("confirmedClinicalSummary", {})
        text_parts = ["Clinical intake summary."]
        symptoms = summary.get("symptoms") or []
        if symptoms:
            vals = ", ".join(str(s.get("value")) for s in symptoms if s.get("value") is not None)
            if vals:
                text_parts.append(f"Confirmed symptoms: {vals}.")
        if summary.get("location"):
            text_parts.append(f"Location: {summary['location']}.")
        if summary.get("severity") is not None:
            text_parts.append(f"Severity: {summary['severity']}.")
        if summary.get("duration"):
            text_parts.append(f"Duration: {summary['duration']}.")
        if summary.get("onset"):
            text_parts.append(f"Onset: {summary['onset']}.")
        text_parts.append("This is a communication aid, not a diagnosis.")
        return {
            "sessionId": session_id,
            "text": " ".join(text_parts),
            "synthetic": bool(session.get("synthetic", True)),
            "ttsProvider": None,
        }
