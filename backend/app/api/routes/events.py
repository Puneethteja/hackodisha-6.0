from datetime import datetime
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect

from app.core.state import store
from app.core.security import require_role
from app.core.exceptions import SignalCareError
from app.schemas.events import CommunicationEvent
from app.websocket.manager import manager

router = APIRouter(tags=["events"])


def _slot_from_event(event: dict) -> dict | None:
    if event.get("type") == "slot.removed":
        slot_id = event.get("payload", {}).get("slotId")
        if not isinstance(slot_id, str) or not slot_id:
            raise SignalCareError(422, "INVALID_SLOT_EVENT", "Slot removal requires a slot id")
        return None
    if event.get("type") not in {"slot.proposed", "slot.confirmed", "slot.corrected"}:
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
    if event["type"] == "slot.proposed" and confirmed:
        raise SignalCareError(422, "INVALID_SLOT_EVENT", "Proposed slots cannot be confirmed")
    if event["type"] == "slot.confirmed" and not confirmed:
        raise SignalCareError(422, "INVALID_SLOT_EVENT", "Confirmed event must have confirmed=true")
    return slot


async def _apply_slot_event(session_id: str, event: dict) -> None:
    if event.get("type") == "slot.removed":
        _slot_from_event(event)
        slot_id = event["payload"]["slotId"]
        await store.collection("clinical_slots").delete_many({"id": slot_id, "sessionId": session_id})
        return
    slot = _slot_from_event(event)
    if slot is None:
        return
    document = {
        "id": slot["id"],
        "sessionId": session_id,
        "name": slot["name"].strip(),
        "value": slot["value"],
        "source": slot["source"],
        "confidence": slot["confidence"],
        "confirmed": slot["confirmed"],
        "ts": slot.get("ts") or event["ts"],
    }
    await store.collection("clinical_slots").update_one(
        {"id": document["id"], "sessionId": session_id},
        {"$set": document},
        upsert=True,
    )


@router.post("/sessions/{session_id}/events", status_code=201)
async def add_event(session_id: str, payload: CommunicationEvent, claims=Depends(require_role("patient", "staff", "doctor", "admin"))):
    if payload.sessionId != session_id:
        raise SignalCareError(422, "SESSION_ID_MISMATCH", "Event sessionId must match the route")
    collection = store.collection("communication_events")
    existing = await collection.find_one({"sessionId": session_id, "seq": payload.seq})
    if existing:
        same_id = (
            payload.payload.get("clientEventId")
            and payload.payload.get("clientEventId") == existing.get("payload", {}).get("clientEventId")
        )
        if not same_id:
            raise SignalCareError(409, "DUPLICATE_SEQUENCE", "Event sequence already exists")
        await _apply_slot_event(session_id, existing)
        return {"accepted": True, "duplicate": True, "event": existing}
    document = payload.model_dump()
    document["ts"] = document["ts"].isoformat()
    session = await store.collection("sessions").find_one({"id": session_id})
    if not session:
        raise SignalCareError(404, "SESSION_NOT_FOUND", "Session not found")
    _slot_from_event(document)
    await collection.insert_one(document)
    await _apply_slot_event(session_id, document)
    await manager.broadcast(session_id, document)
    return {"accepted": True, "event": document}


@router.get("/sessions/{session_id}/events")
async def list_events(session_id: str, claims=Depends(require_role("patient", "staff", "doctor", "admin"))):
    rows = await store.collection("communication_events").find({"sessionId": session_id}).sort("seq", 1).to_list(5000)
    return {"sessionId": session_id, "events": rows}


@router.websocket("/ws/sessions/{session_id}")
async def session_socket(websocket: WebSocket, session_id: str):
    await manager.connect(websocket, session_id)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket, session_id)
