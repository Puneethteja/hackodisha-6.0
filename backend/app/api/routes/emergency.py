from fastapi import APIRouter, Depends

from app.core.state import store
from app.core.security import require_role
from app.core.exceptions import SignalCareError

router = APIRouter(prefix="/sessions", tags=["emergency"])


@router.get("/{session_id}/alerts")
async def list_alerts(session_id: str, claims=Depends(require_role("staff", "doctor", "admin"))):
    session = await store.collection("sessions").find_one({"id": session_id})
    if not session:
        raise SignalCareError(404, "SESSION_NOT_FOUND", "Session not found")
    alerts = await store.collection("emergency_alerts").find({"sessionId": session_id}).to_list(100)
    return {"sessionId": session_id, "alerts": alerts}
