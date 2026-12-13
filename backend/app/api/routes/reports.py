from fastapi import APIRouter, Depends

from app.core.security import require_role, verify_session_access
from app.core.state import store
from app.schemas.report import ReportReview
from app.services.report_builder import ReportService
from app.services.session_service import SessionService

router = APIRouter(prefix="/sessions", tags=["reports"])
service = ReportService(store)
sessions = SessionService(store)


@router.post("/{session_id}/report")
async def generate_report(session_id: str, claims=Depends(require_role("staff", "doctor", "admin"))):
    session = await sessions.require_active(session_id, allow_closed=True)
    verify_session_access(session, claims)
    return await service.generate(
        session_id,
        actor_role=claims.get("role", "doctor"),
        actor_id=claims.get("sub"),
    )


@router.get("/{session_id}/report")
async def get_report(session_id: str, claims=Depends(require_role("staff", "doctor", "admin"))):
    session = await sessions.require_active(session_id, allow_closed=True)
    verify_session_access(session, claims)
    return await service.get_latest(session_id)


@router.post("/{session_id}/report/review")
async def review_report(
    session_id: str,
    payload: ReportReview,
    claims=Depends(require_role("doctor", "admin")),
):
    session = await sessions.require_active(session_id, allow_closed=True)
    verify_session_access(session, claims)
    return await service.review(
        session_id,
        payload.status,
        actor_role=claims.get("role", "doctor"),
        actor_id=claims.get("sub"),
    )


@router.post("/{session_id}/report/readout")
async def report_readout(session_id: str, claims=Depends(require_role("doctor", "admin"))):
    session = await sessions.require_active(session_id, allow_closed=True)
    verify_session_access(session, claims)
    return await service.readout(session_id)
