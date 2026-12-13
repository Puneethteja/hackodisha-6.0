from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from app.core.exceptions import SignalCareError
from app.models.documents import ensure_utc, ttl_expiry
from app.repositories import SlotRepository
from app.services.alert_service import AlertService
from app.services.audit_service import AuditService
from app.services.event_service import EventService
from app.services.session_service import SessionService


class SlotService:
    def __init__(self, store):
        self.store = store
        self.repo = SlotRepository(store)
        self.sessions = SessionService(store)
        self.events = EventService(store)
        self.alerts = AlertService(store)
        self.audit = AuditService(store)

    async def add_slot(
        self,
        session_id: str,
        payload: dict[str, Any],
        *,
        actor_role: str = "patient",
        actor_id: str | None = None,
    ) -> dict[str, Any]:
        session = await self.sessions.require_active(session_id, allow_closed=False)
        expires_at = ensure_utc(session.get("expiresAt")) or ttl_expiry(24)
        ts_val = payload.get("ts")
        ts_str = ts_val.isoformat() if isinstance(ts_val, datetime) else (ts_val or datetime.now(timezone.utc).isoformat())

        slot = {
            "id": str(uuid4()),
            "sessionId": session_id,
            "name": str(payload["name"]).strip(),
            "value": payload["value"],
            "source": payload["source"],
            "confidence": float(payload["confidence"]),
            "confirmed": bool(payload.get("confirmed", False)),
            "ts": ts_str,
            "expiresAt": expires_at,
        }
        created = await self.repo.create(slot)
        event_type = "slot.confirmed" if created["confirmed"] else "slot.proposed"
        await self.events.publish_server_event(
            session_id,
            event_type,
            {"slot": created},
            expires_at=expires_at,
        )
        await self.audit.record(
            action=event_type,
            resource_type="clinical_slot",
            resource_id=created["id"],
            session_id=session_id,
            actor_role=actor_role,
            actor_id=actor_id,
            details={"name": created["name"], "source": created["source"], "confirmed": created["confirmed"]},
        )
        if created["confirmed"]:
            slots = await self.list_slots(session_id)
            await self.alerts.evaluate_and_persist(session, slots, actor_role=actor_role, actor_id=actor_id)
        return created

    async def list_slots(self, session_id: str) -> list[dict[str, Any]]:
        await self.sessions.require_active(session_id, allow_closed=True)
        return await self.repo.get_by_session(session_id, sort_by="ts", direction=1, limit=1000)

    async def update_slot(
        self,
        session_id: str,
        slot_id: str,
        updates: dict[str, Any],
        *,
        actor_role: str = "patient",
        actor_id: str | None = None,
    ) -> dict[str, Any]:
        if not updates:
            raise SignalCareError(422, "NO_SLOT_UPDATE", "At least one slot field is required")
        session = await self.sessions.require_active(session_id, allow_closed=False)
        existing = await self.repo.get_by_id(slot_id, session_id=session_id)
        if not existing:
            raise SignalCareError(404, "SLOT_NOT_FOUND", "Slot not found")

        clean_updates = dict(updates)
        if "value" in clean_updates:
            clean_updates["ts"] = datetime.now(timezone.utc).isoformat()
        updated = await self.repo.update(slot_id, clean_updates, session_id=session_id)
        if not updated:
            raise SignalCareError(404, "SLOT_NOT_FOUND", "Slot not found")

        expires_at = ensure_utc(session.get("expiresAt")) or ttl_expiry(24)
        event_type = "slot.corrected" if "value" in clean_updates else ("slot.confirmed" if updated.get("confirmed") else "slot.updated")
        await self.events.publish_server_event(
            session_id,
            event_type,
            {"slot": updated},
            expires_at=expires_at,
        )
        await self.audit.record(
            action=event_type,
            resource_type="clinical_slot",
            resource_id=slot_id,
            session_id=session_id,
            actor_role=actor_role,
            actor_id=actor_id,
            details={"fields": sorted(clean_updates.keys()), "confirmed": updated.get("confirmed")},
        )
        if updated.get("confirmed"):
            slots = await self.list_slots(session_id)
            await self.alerts.evaluate_and_persist(session, slots, actor_role=actor_role, actor_id=actor_id)
        return updated

    async def confirm_slot(
        self,
        session_id: str,
        slot_id: str,
        *,
        confirmed: bool = True,
        value: Any | None = None,
        source: str | None = None,
        actor_role: str = "patient",
        actor_id: str | None = None,
    ) -> dict[str, Any]:
        updates: dict[str, Any] = {"confirmed": confirmed}
        if value is not None:
            updates["value"] = value
        if source is not None:
            updates["source"] = source
        return await self.update_slot(session_id, slot_id, updates, actor_role=actor_role, actor_id=actor_id)

    async def remove_slot(
        self,
        session_id: str,
        slot_id: str,
        *,
        actor_role: str = "patient",
        actor_id: str | None = None,
    ) -> dict[str, Any]:
        session = await self.sessions.require_active(session_id, allow_closed=False)
        deleted = await self.repo.delete(slot_id, session_id=session_id)
        if deleted == 0:
            raise SignalCareError(404, "SLOT_NOT_FOUND", "Slot not found")
        expires_at = ensure_utc(session.get("expiresAt")) or ttl_expiry(24)
        await self.events.publish_server_event(
            session_id,
            "slot.removed",
            {"slotId": slot_id},
            expires_at=expires_at,
        )
        await self.audit.record(
            action="slot.removed",
            resource_type="clinical_slot",
            resource_id=slot_id,
            session_id=session_id,
            actor_role=actor_role,
            actor_id=actor_id,
        )
        return {"deleted": True, "slotId": slot_id, "sessionId": session_id}
