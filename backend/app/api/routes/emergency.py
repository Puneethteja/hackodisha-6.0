from fastapi import APIRouter, Depends

from app.core.security import require_role, verify_session_access
from app.core.state import store
from app.schemas.emergency import AlertAckRequest
from app.services.alert_service import AlertService
from app.services.session_service import SessionService

router = APIRouter(prefix="/sessions", tags=["emergency"])
alerts = AlertService(store)
sessions = SessionService(store)


@router.get("/{session_id}/alerts")
async def list_alerts(session_id: str, claims=Depends(require_role("staff", "doctor", "admin"))):
    session = await sessions.require_active(session_id, allow_closed=True)
    verify_session_access(session, claims)
    rows = await alerts.list_for_session(session_id)
    return {"sessionId": session_id, "alerts": rows}


@router.post("/{session_id}/alerts/{alert_id}/ack")
async def acknowledge_alert(
    session_id: str,
    alert_id: str,
    payload: AlertAckRequest,
    claims=Depends(require_role("doctor", "staff", "admin")),
):
    session = await sessions.require_active(session_id, allow_closed=True)
    verify_session_access(session, claims)
    return await alerts.acknowledge(
        session_id,
        alert_id,
        status=payload.status,
        note=payload.note,
        actor_role=claims.get("role", "doctor"),
        actor_id=claims.get("sub"),
    )
