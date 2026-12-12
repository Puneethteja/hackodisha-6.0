from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends

from app.core.state import store
from app.core.security import require_role
from app.core.exceptions import SignalCareError
from app.schemas.slot import SlotCreate, SlotUpdate

router = APIRouter(prefix="/sessions", tags=["slots"])


@router.post("/{session_id}/slots", status_code=201)
async def add_slot(session_id: str, payload: SlotCreate, claims=Depends(require_role("patient", "staff", "doctor", "admin"))):
    session = await store.collection("sessions").find_one({"id": session_id})
    if not session:
        raise SignalCareError(404, "SESSION_NOT_FOUND", "Session not found")
    slot = payload.model_dump()
    slot.update({
        "id": str(uuid4()),
        "sessionId": session_id,
        "ts": (slot["ts"] or datetime.now(timezone.utc)).isoformat(),
    })
    await store.collection("clinical_slots").insert_one(slot)
    return slot


@router.get("/{session_id}/slots")
async def list_slots(session_id: str, claims=Depends(require_role("patient", "staff", "doctor", "admin"))):
    rows = await store.collection("clinical_slots").find({"sessionId": session_id}).sort("ts", 1).to_list(1000)
    return {"sessionId": session_id, "slots": rows}


@router.patch("/{session_id}/slots/{slot_id}")
async def update_slot(session_id: str, slot_id: str, payload: SlotUpdate, claims=Depends(require_role("patient", "staff", "doctor", "admin"))):
    update = payload.model_dump(exclude_none=True)
    if not update:
        raise SignalCareError(422, "NO_SLOT_UPDATE", "At least one slot field is required")
    result = await store.collection("clinical_slots").update_one(
        {"id": slot_id, "sessionId": session_id},
        {"$set": update},
    )
    if getattr(result, "matched_count", 0) == 0:
        raise SignalCareError(404, "SLOT_NOT_FOUND", "Slot not found")
    slot = await store.collection("clinical_slots").find_one({"id": slot_id, "sessionId": session_id})
    return slot
