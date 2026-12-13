from fastapi import APIRouter, Depends, Query

from app.core.exceptions import SignalCareError
from app.core.security import require_role, verify_session_access
from app.core.state import store
from app.schemas.session import ConsentRequest, SessionCreate, SessionUpdate
from app.services.audit_service import AuditService
from app.services.event_service import EventService
from app.services.session_service import SessionService

router = APIRouter(prefix="/sessions", tags=["sessions"])
service = SessionService(store)
events = EventService(store)
audit = AuditService(store)


@router.get("")
async def list_sessions(
    limit: int = Query(default=100, ge=1, le=500),
    claims=Depends(require_role("staff", "doctor", "admin")),
):
    sessions = await service.list(limit)
    return {"sessions": sessions}


@router.post("", status_code=201)
async def create_session(payload: SessionCreate, claims=Depends(require_role("patient", "staff", "doctor", "admin"))):
    data = payload.model_dump()
    if claims.get("role") == "patient" and claims.get("sub") and not data.get("patientId"):
        data["patientId"] = claims.get("sub")
    return await service.create(data, actor_role=claims.get("role", "patient"), actor_id=claims.get("sub"))


@router.get("/{session_id}")
async def get_session(session_id: str, claims=Depends(require_role("patient", "staff", "doctor", "admin"))):
    session = await service.get(session_id)
    if not session:
        raise SignalCareError(404, "SESSION_NOT_FOUND", "Session not found or expired")
    verify_session_access(session, claims)
    return session


@router.get("/{session_id}/status")
async def get_session_status(session_id: str, claims=Depends(require_role("patient", "staff", "doctor", "admin"))):
    session = await service.get(session_id)
    if not session:
        raise SignalCareError(404, "SESSION_NOT_FOUND", "Session not found or expired")
    verify_session_access(session, claims)
    return await service.get_status(session_id)


@router.patch("/{session_id}")
async def update_session(
    session_id: str,
    payload: SessionUpdate,
    claims=Depends(require_role("staff", "doctor", "admin")),
):
    existing = await service.get(session_id)
    if not existing:
        raise SignalCareError(404, "SESSION_NOT_FOUND", "Session not found")
    verify_session_access(existing, claims)
    update = payload.model_dump(exclude_none=True)
    session = await service.update(
        session_id,
        update,
        actor_role=claims.get("role", "staff"),
        actor_id=claims.get("sub"),
    )
    if not session:
        raise SignalCareError(404, "SESSION_NOT_FOUND", "Session not found")
    await events.publish_server_event(
        session_id,
        "session.updated",
        {"status": session["status"], "fields": sorted(update.keys())},
    )
    return session


@router.post("/{session_id}/consent")
async def set_consent(
    session_id: str,
    payload: ConsentRequest,
    claims=Depends(require_role("patient", "staff", "admin")),
):
    existing = await service.get(session_id)
    if not existing:
        raise SignalCareError(404, "SESSION_NOT_FOUND", "Session not found")
    verify_session_access(existing, claims)
    updated = await service.record_consent(
        session_id,
        granted=payload.granted,
        scope=payload.scope,
        actor_role=claims.get("role", "patient"),
        actor_id=claims.get("sub"),
    )
    if not updated:
        raise SignalCareError(404, "SESSION_NOT_FOUND", "Session not found")
    await events.publish_server_event(
        session_id,
        "session.consent",
        {"granted": payload.granted, "scope": payload.scope},
    )
    return updated


@router.post("/{session_id}/close")
async def close_session(session_id: str, claims=Depends(require_role("staff", "doctor", "admin"))):
    existing = await service.get(session_id)
    if not existing:
        raise SignalCareError(404, "SESSION_NOT_FOUND", "Session not found")
    verify_session_access(existing, claims)
    session = await service.close(
        session_id,
        actor_role=claims.get("role", "staff"),
        actor_id=claims.get("sub"),
    )
    if not session:
        raise SignalCareError(404, "SESSION_NOT_FOUND", "Session not found")
    await events.publish_server_event(session_id, "session.closed", {"status": "closed"})
    return session


@router.get("/{session_id}/audit")
async def get_session_audit(
    session_id: str,
    limit: int = Query(default=200, ge=1, le=1000),
    claims=Depends(require_role("staff", "doctor", "admin")),
):
    existing = await service.get(session_id)
    if not existing:
        raise SignalCareError(404, "SESSION_NOT_FOUND", "Session not found or expired")
    verify_session_access(existing, claims)
    rows = await audit.list_for_session(session_id, limit=limit)
    return {"sessionId": session_id, "auditEvents": rows}
