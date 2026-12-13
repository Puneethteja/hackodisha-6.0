from fastapi import APIRouter, Depends

from app.core.security import require_role, verify_session_access
from app.core.state import store
from app.schemas.note import DoctorNoteCreate
from app.services.note_service import DoctorNoteService
from app.services.session_service import SessionService

router = APIRouter(prefix="/sessions", tags=["notes"])
service = DoctorNoteService(store)
sessions = SessionService(store)


@router.get("/{session_id}/notes")
async def list_notes(session_id: str, claims=Depends(require_role("doctor", "staff", "admin"))):
    session = await sessions.require_active(session_id, allow_closed=True)
    verify_session_access(session, claims)
    notes = await service.list_notes(session_id)
    return {"sessionId": session_id, "notes": notes}


@router.post("/{session_id}/notes", status_code=201)
async def create_note(
    session_id: str,
    payload: DoctorNoteCreate,
    claims=Depends(require_role("doctor", "admin")),
):
    session = await sessions.require_active(session_id, allow_closed=True)
    verify_session_access(session, claims)
    return await service.add_note(
        session_id,
        payload.content,
        actor_role=claims.get("role", "doctor"),
        actor_id=claims.get("sub"),
    )
