from fastapi import APIRouter, Depends

from app.core.state import store
from app.core.security import require_role
from app.core.exceptions import SignalCareError
from app.schemas.instruction import InstructionDraftRequest, InstructionApproveRequest, InstructionAckRequest
from app.services.instruction_service import InstructionService

router = APIRouter(prefix="/sessions", tags=["instructions"])
service = InstructionService(store)


@router.get("/{session_id}/instructions")
async def list_instructions(session_id: str, claims=Depends(require_role("patient", "doctor", "staff", "admin"))):
    session = await store.collection("sessions").find_one({"id": session_id})
    if not session:
        raise SignalCareError(404, "SESSION_NOT_FOUND", "Session not found")
    cards = await store.collection("instruction_cards").find({"sessionId": session_id}).to_list(500)
    if claims.get("role") == "patient":
        cards = [card for card in cards if card.get("doctorApproved") is True]
    return {"sessionId": session_id, "cards": cards}


@router.post("/{session_id}/instructions/draft")
async def draft_instructions(session_id: str, payload: InstructionDraftRequest, claims=Depends(require_role("doctor", "staff", "admin"))):
    session = await store.collection("sessions").find_one({"id": session_id})
    if not session:
        raise SignalCareError(404, "SESSION_NOT_FOUND", "Session not found")
    return await service.draft(session_id, payload.transcript, payload.provider)


@router.post("/{session_id}/instructions/approve")
async def approve_instruction(session_id: str, payload: InstructionApproveRequest, claims=Depends(require_role("doctor", "admin"))):
    try:
        return await service.approve(session_id, payload.cardId)
    except KeyError as exc:
        raise SignalCareError(404, "CARD_NOT_FOUND", str(exc))
    except ValueError as exc:
        raise SignalCareError(422, "CARD_NOT_VALIDATED", str(exc))


@router.post("/{session_id}/instructions/{card_id}/ack")
async def acknowledge_instruction(session_id: str, card_id: str, payload: InstructionAckRequest, claims=Depends(require_role("patient", "staff", "admin"))):
    try:
        return await service.acknowledge(session_id, card_id, payload.status)
    except KeyError as exc:
        raise SignalCareError(404, "CARD_NOT_FOUND", str(exc))
    except ValueError as exc:
        raise SignalCareError(422, "CARD_NOT_APPROVED", str(exc))
