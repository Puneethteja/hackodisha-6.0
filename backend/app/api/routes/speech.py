from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.core.state import store
from app.core.security import require_role
from app.core.exceptions import SignalCareError
from app.integrations.gnani.provider import GnaniProvider, GnaniUnavailable
from app.integrations.featherless.provider import FeatherlessProvider, FeatherlessUnavailable
from app.integrations.adaption.provider import AdaptionProvider
from app.websocket.manager import manager
from app.websocket.events import make_event

router = APIRouter(tags=["speech"])
settings = get_settings()


class TypedTranscript(BaseModel):
    text: str = Field(min_length=1, max_length=10000)
    language: str = "en-IN"


@router.post("/sessions/{session_id}/speech/transcript")
async def typed_transcript(session_id: str, payload: TypedTranscript, claims=Depends(require_role("doctor", "staff", "admin"))):
    session = await store.collection("sessions").find_one({"id": session_id})
    if not session:
        raise SignalCareError(404, "SESSION_NOT_FOUND", "Session not found")
    event = make_event(session_id, int(session.get("lastSeq", 0)) + 1, "stt.final", {
        "text": payload.text,
        "language": payload.language,
        "source": "typed",
        "provider": None,
    })
    await store.collection("communication_events").insert_one(event)
    await manager.broadcast(session_id, event)
    return {"accepted": True, "event": event}


@router.get("/providers/status")
async def provider_status(claims=Depends(require_role("staff", "doctor", "admin"))):
    adaption = AdaptionProvider(settings.adaption_api_key, settings.adaption_base_url)
    return {
        "gnani": {"configured": bool(settings.gnani_api_key and settings.gnani_base_url), "realIntegrationTested": False},
        "featherless": {"configured": bool(settings.featherless_api_key and settings.featherless_model), "realIntegrationTested": False},
        "adaption": adaption.status(),
    }


@router.websocket("/ws/stt/{session_id}")
async def stt_socket(websocket: WebSocket, session_id: str):
    await manager.connect(websocket, session_id)
    provider = GnaniProvider(settings.gnani_api_key, settings.gnani_base_url, settings.provider_timeout_seconds)
    try:
        while True:
            message = await websocket.receive()
            if message["type"] == "websocket.disconnect":
                break
            if "text" in message:
                payload = message["text"]
                event = make_event(session_id, 1, "stt.status", {
                    "fallback": "typed_text",
                    "text": payload,
                    "provider": None,
                    "message": "Gnani unavailable; accepted typed STT-compatible text",
                })
                await websocket.send_json(event)
            elif "bytes" in message:
                try:
                    result = await provider.transcribe_chunk(session_id, message["bytes"])
                    event = make_event(session_id, 1, "stt.final", result)
                    await websocket.send_json(event)
                except (GnaniUnavailable, Exception) as exc:
                    event = make_event(session_id, 1, "stt.status", {
                        "fallback": "typed_text",
                        "provider": None,
                        "message": "Gnani unavailable",
                        "error": type(exc).__name__,
                    })
                    await websocket.send_json(event)
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(websocket, session_id)
