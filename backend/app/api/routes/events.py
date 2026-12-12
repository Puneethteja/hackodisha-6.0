from datetime import datetime
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect

from app.core.state import store
from app.core.security import require_role
from app.core.exceptions import SignalCareError
from app.schemas.events import CommunicationEvent
from app.websocket.manager import manager

router = APIRouter(tags=["events"])


@router.post("/sessions/{session_id}/events", status_code=201)
async def add_event(session_id: str, payload: CommunicationEvent, claims=Depends(require_role("patient", "staff", "doctor", "admin"))):
    if payload.sessionId != session_id:
        raise SignalCareError(422, "SESSION_ID_MISMATCH", "Event sessionId must match the route")
    collection = store.collection("communication_events")
    existing = await collection.find_one({"sessionId": session_id, "seq": payload.seq})
    if existing:
        raise SignalCareError(409, "DUPLICATE_SEQUENCE", "Event sequence already exists")
    document = payload.model_dump()
    document["ts"] = document["ts"].isoformat()
    await collection.insert_one(document)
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
