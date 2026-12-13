from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.core.exceptions import SignalCareError
from app.models.documents import ensure_utc, sanitize_document, ttl_expiry
from app.repositories import EventRepository, SessionRepository, SlotRepository
from app.websocket.events import make_event
from app.websocket.manager import manager


def validate_slot_event_payload(event: dict[str, Any]) -> dict[str, Any] | None:
    event_type = event.get("type")
    if event_type == "slot.removed":
        slot_id = event.get("payload", {}).get("slotId")
        if not isinstance(slot_id, str) or not slot_id:
            raise SignalCareError(422, "INVALID_SLOT_EVENT", "Slot removal requires a slot id")
        return None
    if event_type not in {"slot.proposed", "slot.confirmed", "slot.corrected"}:
        return None
    slot = event.get("payload", {}).get("slot")
    if not isinstance(slot, dict):
        raise SignalCareError(422, "INVALID_SLOT_EVENT", "Slot event payload must contain a slot object")
    if not isinstance(slot.get("id"), str) or not slot["id"]:
        raise SignalCareError(422, "INVALID_SLOT_EVENT", "Slot event requires a slot id")
    if not isinstance(slot.get("name"), str) or not slot["name"].strip():
        raise SignalCareError(422, "INVALID_SLOT_EVENT", "Slot event requires a name")
    if "value" not in slot or slot["value"] is None:
        raise SignalCareError(422, "INVALID_SLOT_EVENT", "Slot event requires a value")
    if slot.get("source") not in {"sign", "tap"}:
        raise SignalCareError(422, "INVALID_SLOT_EVENT", "Slot source must be sign or tap")
    confidence = slot.get("confidence")
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not 0 <= confidence <= 1:
        raise SignalCareError(422, "INVALID_SLOT_EVENT", "Slot confidence must be between 0 and 1")
    confirmed = slot.get("confirmed")
    if not isinstance(confirmed, bool):
        raise SignalCareError(422, "INVALID_SLOT_EVENT", "Slot confirmation must be explicit")
    if event_type == "slot.proposed" and confirmed:
        raise SignalCareError(422, "INVALID_SLOT_EVENT", "Proposed slots cannot be confirmed")
    if event_type == "slot.confirmed" and not confirmed:
        raise SignalCareError(422, "INVALID_SLOT_EVENT", "Confirmed event must have confirmed=true")
    return slot


class EventService:
    def __init__(self, store):
        self.store = store
        self.event_repo = EventRepository(store)
        self.session_repo = SessionRepository(store)
        self.slot_repo = SlotRepository(store)

    async def apply_slot_event(self, session_id: str, event: dict[str, Any], expires_at: datetime) -> None:
        if event.get("type") == "slot.removed":
            validate_slot_event_payload(event)
            slot_id = event["payload"]["slotId"]
            await self.slot_repo.delete(slot_id, session_id=session_id)
            return
        slot = validate_slot_event_payload(event)
        if slot is None:
            return
        document = {
            "id": slot["id"],
            "sessionId": session_id,
            "name": slot["name"].strip(),
            "value": slot["value"],
            "source": slot["source"],
            "confidence": float(slot["confidence"]),
            "confirmed": slot["confirmed"],
            "ts": slot.get("ts") or event["ts"],
            "expiresAt": expires_at,
        }
        await self.slot_repo.upsert_slot(session_id, document["id"], document)

    async def ingest_event(self, session_id: str, event_data: dict[str, Any]) -> dict[str, Any]:
        if event_data["sessionId"] != session_id:
            raise SignalCareError(422, "SESSION_ID_MISMATCH", "Event sessionId must match the route")

        existing = await self.event_repo.get_by_seq(session_id, event_data["seq"])
        session = await self.session_repo.get_by_id(session_id)
        if not session:
            raise SignalCareError(404, "SESSION_NOT_FOUND", "Session not found")
        expires_at = ensure_utc(session.get("expiresAt")) or ttl_expiry(24)
        if expires_at <= datetime.now(timezone.utc):
            raise SignalCareError(404, "SESSION_NOT_FOUND", "Session not found or expired")

        if existing:
            client_event_id = (event_data.get("payload") or {}).get("clientEventId")
            existing_id = (existing.get("payload") or {}).get("clientEventId")
            if not (client_event_id and client_event_id == existing_id):
                raise SignalCareError(409, "DUPLICATE_SEQUENCE", "Event sequence already exists")
            await self.apply_slot_event(session_id, existing, expires_at)
            return {"accepted": True, "duplicate": True, "event": existing}

        if session.get("status") in {"closed", "expired"}:
            raise SignalCareError(409, "SESSION_CLOSED", f"Session is {session['status']} and cannot accept new events")

        document = dict(event_data)
        if isinstance(document["ts"], datetime):
            document["ts"] = document["ts"].isoformat()
        validate_slot_event_payload(document)

        stored_doc = dict(document)
        stored_doc["expiresAt"] = expires_at
        await self.event_repo.create(stored_doc)
        await self.session_repo.advance_seq(session_id, document["seq"])

        session_updates: dict[str, Any] = {"updatedAt": datetime.now(timezone.utc)}
        if document["type"] == "recognition.failed":
            session_updates["failedAttempts"] = int(session.get("failedAttempts", 0)) + 1
        elif document["type"] == "interpreter.requested":
            session_updates["interpreterButton"] = bool((document.get("payload") or {}).get("pressed", True))
        await self.session_repo.update(session_id, session_updates)

        await self.apply_slot_event(session_id, document, expires_at)
        clean_event = sanitize_document(document, strip_ttl=True) or document
        await manager.broadcast(session_id, clean_event)
        return {"accepted": True, "event": clean_event}

    async def publish_server_event(
        self,
        session_id: str,
        event_type: str,
        payload: dict[str, Any],
        *,
        persist: bool = True,
        expires_at: datetime | None = None,
    ) -> dict[str, Any]:
        max_existing = await self.event_repo.max_seq(session_id)
        seq = await self.session_repo.allocate_next_seq(session_id, min_seq=max_existing)
        event = make_event(session_id, seq, event_type, payload)
        if persist:
            stored = dict(event)
            stored["expiresAt"] = expires_at or ttl_expiry(24)
            await self.event_repo.create(stored)
        await self.session_repo.update(session_id, {"updatedAt": datetime.now(timezone.utc)})
        await manager.broadcast(session_id, event)
        return event

    async def list_events(self, session_id: str, *, since_seq: int = 0) -> list[dict[str, Any]]:
        return await self.event_repo.list_since(session_id, since_seq=since_seq)
