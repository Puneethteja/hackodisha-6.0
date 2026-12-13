from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.encoders import jsonable_encoder

from app.core.security import require_role, verify_session_access, verify_websocket_auth, verify_websocket_session_access
from app.core.state import store
from app.repositories import SlotRepository
from app.schemas.events import CommunicationEvent
from app.services.alert_service import AlertService
from app.services.event_service import EventService
from app.services.session_service import SessionService
from app.websocket.manager import manager

router = APIRouter(tags=["events"])
sessions = SessionService(store)
events = EventService(store)
alerts = AlertService(store)
slot_repo = SlotRepository(store)


@router.post("/sessions/{session_id}/events", status_code=201)
async def add_event(
    session_id: str,
    payload: CommunicationEvent,
    claims=Depends(require_role("patient", "staff", "doctor", "admin")),
):
    session = await sessions.require_active(session_id, allow_closed=True)
    verify_session_access(session, claims)
    result = await events.ingest_event(session_id, payload.model_dump())

    if not result.get("duplicate") and payload.type in {
        "slot.confirmed",
        "slot.corrected",
        "intake.finalized",
        "recognition.failed",
        "interpreter.requested",
    }:
        updated_session = await sessions.get(session_id) or session
        slot_rows = await slot_repo.get_by_session(session_id, sort_by="ts", direction=1, limit=1000)
        await alerts.evaluate_and_persist(
            updated_session,
            slot_rows,
            actor_role=claims.get("role", "patient"),
            actor_id=claims.get("sub"),
        )
    return result


@router.get("/sessions/{session_id}/events")
async def list_events(
    session_id: str,
    sinceSeq: int = Query(default=0, ge=0),
    claims=Depends(require_role("patient", "staff", "doctor", "admin")),
):
    session = await sessions.require_active(session_id, allow_closed=True)
    verify_session_access(session, claims)
    rows = await events.list_events(session_id, since_seq=sinceSeq)
    return {"sessionId": session_id, "events": rows}


@router.websocket("/ws/sessions/{session_id}")
async def session_socket(websocket: WebSocket, session_id: str):
    try:
        claims = verify_websocket_auth(websocket)
    except HTTPException:
        await websocket.close(code=4401)
        return

    session = await sessions.get(session_id)
    if not session:
        await websocket.close(code=4404)
        return
    try:
        verify_websocket_session_access(session_id, session, claims)
    except HTTPException:
        await websocket.close(code=4403)
        return

    await manager.connect(websocket, session_id)
    try:
        since_raw = websocket.query_params.get("sinceSeq")
        if since_raw is not None:
            try:
                since_seq = max(0, int(since_raw))
            except ValueError:
                since_seq = 0
            replay_events = await events.list_events(session_id, since_seq=since_seq)
            for item in replay_events:
                await websocket.send_json(jsonable_encoder(item))

        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket, session_id)
    except Exception:
        manager.disconnect(websocket, session_id)
