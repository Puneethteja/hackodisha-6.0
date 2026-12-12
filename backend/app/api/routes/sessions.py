from fastapi import APIRouter, Depends
from fastapi import Query

from app.core.state import store
from app.core.security import require_role
from app.core.exceptions import SignalCareError
from app.schemas.session import SessionCreate, SessionUpdate, ConsentRequest
from app.services.session_service import SessionService

router = APIRouter(prefix="/sessions", tags=["sessions"])
service = SessionService(store)


@router.get("")
async def list_sessions(
    limit: int = Query(default=100, ge=1, le=500),
    claims=Depends(require_role("staff", "doctor", "admin")),
):
    sessions = await service.list(limit)
    return {"sessions": sessions}


@router.post("", status_code=201)
async def create_session(payload: SessionCreate, claims=Depends(require_role("patient", "staff", "doctor", "admin"))):
    session = await service.create(payload.model_dump())
    return session


@router.get("/{session_id}")
async def get_session(session_id: str, claims=Depends(require_role("patient", "staff", "doctor", "admin"))):
    session = await service.get(session_id)
    if not session:
        raise SignalCareError(404, "SESSION_NOT_FOUND", "Session not found or expired")
    return session


@router.patch("/{session_id}")
async def update_session(session_id: str, payload: SessionUpdate, claims=Depends(require_role("staff", "doctor", "admin"))):
    update = payload.model_dump(exclude_none=True)
    session = await service.update(session_id, update)
    if not session:
        raise SignalCareError(404, "SESSION_NOT_FOUND", "Session not found")
    return session


@router.post("/{session_id}/consent")
async def set_consent(session_id: str, payload: ConsentRequest, claims=Depends(require_role("patient", "staff", "admin"))):
    session = await service.get(session_id)
    if not session:
        raise SignalCareError(404, "SESSION_NOT_FOUND", "Session not found")
    updated = await service.update(
        session_id,
        {"consent": payload.model_dump(), "status": "intake" if payload.granted else "created"},
    )
    return updated


@router.post("/{session_id}/close")
async def close_session(session_id: str, claims=Depends(require_role("staff", "doctor", "admin"))):
    session = await service.close(session_id)
    if not session:
        raise SignalCareError(404, "SESSION_NOT_FOUND", "Session not found")
    return session
