from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.core.exceptions import SignalCareError
from app.models.documents import ensure_utc, ttl_expiry
from app.repositories import AlertRepository
from app.services.audit_service import AuditService
from app.services.event_service import EventService
from app.services.rule_engine import RuleEngine, build_session_state


class AlertService:
    def __init__(self, store, engine: RuleEngine | None = None):
        self.store = store
        self.engine = engine or RuleEngine()
        self.repo = AlertRepository(store)
        self.audit = AuditService(store)
        self.events = EventService(store)

    async def evaluate_and_persist(
        self,
        session: dict[str, Any],
        slots: list[dict[str, Any]],
        *,
        actor_role: str = "system",
        actor_id: str | None = None,
    ) -> dict[str, Any]:
        session_id = session["id"]
        state = build_session_state(session, slots)
        result = self.engine.evaluate(state)
        now = datetime.now(timezone.utc)
        expires_at = ensure_utc(session.get("expiresAt")) or ttl_expiry(24, now)
        new_alerts: list[dict[str, Any]] = []

        for rule_id in result["fired"]:
            existing = await self.repo.get_by_session_and_rule(session_id, rule_id)
            if existing:
                continue
            rule = self.engine.get_rule(rule_id) or {}
            alert = {
                "id": f"{session_id}-{rule_id}",
                "sessionId": session_id,
                "ruleId": rule_id,
                "rulesetVersion": result["version"],
                "level": rule.get("level", "none"),
                "triggerCondition": rule.get("when", {}),
                "matchedInfo": {
                    "signs": state.get("signs", []),
                    "location": state.get("location"),
                    "severity": state.get("severity"),
                    "amount": state.get("amount"),
                    "onset": state.get("onset"),
                },
                "status": "open",
                "clinicianReviewed": result["clinicianReviewed"],
                "createdAt": now,
                "acknowledgedAt": None,
                "acknowledgedBy": None,
                "auditHistory": [
                    {
                        "action": "alert.created",
                        "ts": now.isoformat(),
                        "level": rule.get("level", "none"),
                        "actorRole": actor_role,
                    }
                ],
                "expiresAt": expires_at,
            }
            try:
                created = await self.repo.create(alert)
            except Exception:
                # Duplicate key race protection when concurrent requests evaluate the same rule.
                continue
            new_alerts.append(created)
            await self.audit.record(
                action="emergency_alert.created",
                resource_type="emergency_alert",
                resource_id=created["id"],
                session_id=session_id,
                actor_role=actor_role,
                actor_id=actor_id,
                details={"ruleId": rule_id, "level": created["level"], "rulesetVersion": result["version"]},
            )
            await self.events.publish_server_event(
                session_id,
                "emergency.alert",
                {
                    "alertId": created["id"],
                    "ruleId": rule_id,
                    "level": created["level"],
                    "rulesetVersion": result["version"],
                    "clinicianReviewed": result["clinicianReviewed"],
                },
                expires_at=expires_at,
            )

        return {"matched": result, "newAlerts": new_alerts}

    async def list_for_session(self, session_id: str) -> list[dict[str, Any]]:
        return await self.repo.get_by_session(session_id, sort_by="createdAt", direction=-1, limit=100)

    async def acknowledge(
        self,
        session_id: str,
        alert_id: str,
        *,
        status: str = "acknowledged",
        note: str | None = None,
        actor_role: str = "doctor",
        actor_id: str | None = None,
    ) -> dict[str, Any]:
        alert = await self.repo.get_by_id(alert_id, session_id=session_id)
        if not alert:
            raise SignalCareError(404, "ALERT_NOT_FOUND", "Emergency alert not found")
        now = datetime.now(timezone.utc)
        history = list(alert.get("auditHistory") or [])
        history.append(
            {
                "action": f"alert.{status}",
                "ts": now.isoformat(),
                "actorRole": actor_role,
                "actorId": actor_id,
                "note": note,
            }
        )
        updated = await self.repo.update(
            alert_id,
            {
                "status": status,
                "acknowledgedAt": now,
                "acknowledgedBy": actor_id or actor_role,
                "auditHistory": history,
            },
            session_id=session_id,
        )
        await self.audit.record(
            action=f"emergency_alert.{status}",
            resource_type="emergency_alert",
            resource_id=alert_id,
            session_id=session_id,
            actor_role=actor_role,
            actor_id=actor_id,
            details={"ruleId": alert["ruleId"], "status": status, "note": note},
        )
        await self.events.publish_server_event(
            session_id,
            "emergency.alert_updated",
            {"alertId": alert_id, "ruleId": alert["ruleId"], "status": status},
        )
        return updated or alert
