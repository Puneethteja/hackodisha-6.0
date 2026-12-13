from fastapi import APIRouter, Depends

from app.core.security import require_role, verify_session_access
from app.core.state import store
from app.schemas.instruction import InstructionAckRequest, InstructionApproveRequest, InstructionDraftRequest
from app.services.instruction_service import InstructionService
from app.services.session_service import SessionService

router = APIRouter(prefix="/sessions", tags=["instructions"])
service = InstructionService(store)
sessions = SessionService(store)


@router.get("/{session_id}/instructions")
async def list_instructions(
    session_id: str,
    claims=Depends(require_role("patient", "doctor", "staff", "admin")),
):
    session = await sessions.require_active(session_id, allow_closed=True)
    verify_session_access(session, claims)
    cards = await service.list_cards(session_id, role=claims.get("role", "doctor"))
    return {"sessionId": session_id, "cards": cards}


@router.post("/{session_id}/instructions/draft")
async def draft_instructions(
    session_id: str,
    payload: InstructionDraftRequest,
    claims=Depends(require_role("doctor", "staff", "admin")),
):
    session = await sessions.require_active(session_id, allow_closed=False)
    verify_session_access(session, claims)
    return await service.draft(
        session_id,
        payload.transcript,
        payload.provider,
        context=payload.context,
        actor_role=claims.get("role", "doctor"),
        actor_id=claims.get("sub"),
    )


@router.post("/{session_id}/instructions/approve")
async def approve_instruction(
    session_id: str,
    payload: InstructionApproveRequest,
    claims=Depends(require_role("doctor", "admin")),
):
    session = await sessions.require_active(session_id, allow_closed=False)
    verify_session_access(session, claims)
    return await service.approve(
        session_id,
        payload.cardId,
        actor_role=claims.get("role", "doctor"),
        actor_id=claims.get("sub"),
    )


@router.post("/{session_id}/instructions/{card_id}/ack")
async def acknowledge_instruction(
    session_id: str,
    card_id: str,
    payload: InstructionAckRequest,
    claims=Depends(require_role("patient", "staff", "admin")),
):
    session = await sessions.require_active(session_id, allow_closed=False)
    verify_session_access(session, claims)
    return await service.acknowledge(
        session_id,
        card_id,
        payload.status,
        actor_role=claims.get("role", "patient"),
        actor_id=claims.get("sub"),
    )
