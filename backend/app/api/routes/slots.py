from fastapi import APIRouter, Depends

from app.core.security import require_role, verify_session_access
from app.core.state import store
from app.schemas.slot import SlotConfirmRequest, SlotCreate, SlotUpdate
from app.services.session_service import SessionService
from app.services.slot_service import SlotService

router = APIRouter(prefix="/sessions", tags=["slots"])
service = SlotService(store)
sessions = SessionService(store)


@router.post("/{session_id}/slots", status_code=201)
async def add_slot(
    session_id: str,
    payload: SlotCreate,
    claims=Depends(require_role("patient", "staff", "doctor", "admin")),
):
    session = await sessions.require_active(session_id, allow_closed=False)
    verify_session_access(session, claims)
    return await service.add_slot(
        session_id,
        payload.model_dump(),
        actor_role=claims.get("role", "patient"),
        actor_id=claims.get("sub"),
    )


@router.get("/{session_id}/slots")
async def list_slots(session_id: str, claims=Depends(require_role("patient", "staff", "doctor", "admin"))):
    session = await sessions.require_active(session_id, allow_closed=True)
    verify_session_access(session, claims)
    rows = await service.list_slots(session_id)
    return {"sessionId": session_id, "slots": rows}


@router.patch("/{session_id}/slots/{slot_id}")
async def update_slot(
    session_id: str,
    slot_id: str,
    payload: SlotUpdate,
    claims=Depends(require_role("patient", "staff", "doctor", "admin")),
):
    session = await sessions.require_active(session_id, allow_closed=False)
    verify_session_access(session, claims)
    return await service.update_slot(
        session_id,
        slot_id,
        payload.model_dump(exclude_none=True),
        actor_role=claims.get("role", "patient"),
        actor_id=claims.get("sub"),
    )


@router.post("/{session_id}/slots/{slot_id}/confirm")
async def confirm_slot(
    session_id: str,
    slot_id: str,
    payload: SlotConfirmRequest,
    claims=Depends(require_role("patient", "staff", "doctor", "admin")),
):
    session = await sessions.require_active(session_id, allow_closed=False)
    verify_session_access(session, claims)
    return await service.confirm_slot(
        session_id,
        slot_id,
        confirmed=payload.confirmed,
        value=payload.value,
        source=payload.source,
        actor_role=claims.get("role", "patient"),
        actor_id=claims.get("sub"),
    )


@router.delete("/{session_id}/slots/{slot_id}")
async def delete_slot(
    session_id: str,
    slot_id: str,
    claims=Depends(require_role("patient", "staff", "doctor", "admin")),
):
    session = await sessions.require_active(session_id, allow_closed=False)
    verify_session_access(session, claims)
    return await service.remove_slot(
        session_id,
        slot_id,
        actor_role=claims.get("role", "patient"),
        actor_id=claims.get("sub"),
    )
