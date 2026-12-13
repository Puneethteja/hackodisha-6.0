from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field

from app.core.config import get_settings
from app.core.exceptions import SignalCareError
from app.core.security import require_role, verify_session_access, verify_websocket_auth
from app.core.state import store
from app.integrations.adaption.provider import AdaptionProvider
from app.integrations.featherless.provider import FeatherlessProvider
from app.integrations.gnani.provider import GnaniProvider, GnaniUnavailable
from app.services.event_service import EventService
from app.services.session_service import SessionService
from app.websocket.events import make_event
from app.websocket.manager import manager

router = APIRouter(tags=["speech"])
sessions = SessionService(store)
events = EventService(store)


class TypedTranscript(BaseModel):
    text: str = Field(min_length=1, max_length=10000)
    language: str = Field(default="en-IN", min_length=2, max_length=20)


@router.post("/sessions/{session_id}/speech/transcript")
async def typed_transcript(
    session_id: str,
    payload: TypedTranscript,
    claims=Depends(require_role("doctor", "staff", "admin")),
):
    session = await sessions.require_active(session_id, allow_closed=False)
    verify_session_access(session, claims)
    event = await events.publish_server_event(
        session_id,
        "stt.final",
        {
            "text": payload.text,
            "language": payload.language,
            "source": "typed",
            "provider": None,
        },
    )
    return {"accepted": True, "event": event}


@router.get("/providers/status")
async def provider_status(claims=Depends(require_role("staff", "doctor", "admin"))):
    settings = get_settings()
    gnani = GnaniProvider(
        settings.gnani_api_key,
        settings.gnani_base_url,
        settings.provider_timeout_seconds,
        ws_url=settings.gnani_ws_url,
        model=settings.gnani_model,
        language_code=settings.gnani_language_code,
        sample_rate=settings.gnani_sample_rate,
    )
    featherless = FeatherlessProvider(
        settings.featherless_api_key,
        settings.featherless_base_url,
        settings.featherless_model,
        settings.provider_timeout_seconds,
        settings.provider_retry_limit,
    )
    adaption = AdaptionProvider(settings.adaption_api_key, settings.adaption_base_url, settings.provider_timeout_seconds)
    return {
        "gnani": {
            "configured": gnani.configured,
            "status": "CONFIGURED" if gnani.configured else "BLOCKED_MISSING_CREDENTIALS",
            "realIntegrationTested": False,
        },
        "featherless": {
            "configured": featherless.configured,
            "status": "CONFIGURED" if featherless.configured else "BLOCKED_MISSING_CREDENTIALS",
            "realIntegrationTested": False,
        },
        "adaption": adaption.status(),
    }


@router.post("/providers/adaption/regression")
async def run_adaption_regression(claims=Depends(require_role("staff", "doctor", "admin"))):
    settings = get_settings()
    adaption = AdaptionProvider(settings.adaption_api_key, settings.adaption_base_url, settings.provider_timeout_seconds)
    return adaption.run_parser_regression()


@router.websocket("/ws/stt/{session_id}")
async def stt_socket(websocket: WebSocket, session_id: str):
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
        verify_session_access(session, claims)
    except HTTPException:
        await websocket.close(code=4403)
        return

    settings = get_settings()
    provider = GnaniProvider(
        settings.gnani_api_key,
        settings.gnani_base_url,
        settings.provider_timeout_seconds,
        ws_url=settings.gnani_ws_url,
        model=settings.gnani_model,
        language_code=websocket.query_params.get("lang") or settings.gnani_language_code,
        sample_rate=settings.gnani_sample_rate,
    )

    await manager.connect(websocket, session_id)
    try:
        while True:
            message = await websocket.receive()
            if message["type"] == "websocket.disconnect":
                break
            if "text" in message and message["text"] is not None:
                payload_text = message["text"].strip()
                if not payload_text:
                    continue
                if not provider.configured:
                    event = make_event(
                        session_id,
                        int(session.get("lastSeq", 0)) + 1,
                        "stt.status",
                        {
                            "fallback": "typed_text",
                            "text": payload_text,
                            "provider": None,
                            "message": "Gnani unavailable; accepted typed STT-compatible text",
                        },
                    )
                    await websocket.send_json(event)
                else:
                    saved = await events.publish_server_event(
                        session_id,
                        "stt.final",
                        {
                            "text": payload_text,
                            "language": provider.language_code,
                            "source": "typed",
                            "provider": None,
                        },
                    )
                    await websocket.send_json(saved)
            elif "bytes" in message and message["bytes"] is not None:
                audio_bytes = message["bytes"]
                try:
                    result = await provider.transcribe_chunk(session_id, audio_bytes)
                    saved = await events.publish_server_event(
                        session_id,
                        "stt.final",
                        {
                            "text": result.get("text"),
                            "language": result.get("language"),
                            "confidence": result.get("confidence"),
                            "provider": "gnani",
                            "source": "gnani",
                        },
                    )
                    await websocket.send_json(saved)
                except ValueError as exc:
                    err_event = make_event(
                        session_id,
                        1,
                        "stt.status",
                        {
                            "fallback": "typed_text",
                            "provider": "gnani",
                            "message": str(exc),
                            "error": "INVALID_AUDIO_CHUNK",
                        },
                    )
                    await websocket.send_json(err_event)
                except (GnaniUnavailable, Exception) as exc:
                    err_event = make_event(
                        session_id,
                        1,
                        "stt.status",
                        {
                            "fallback": "typed_text",
                            "provider": None,
                            "message": "Gnani unavailable",
                            "error": type(exc).__name__,
                        },
                    )
                    await websocket.send_json(err_event)
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(websocket, session_id)
