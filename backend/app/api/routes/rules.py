from fastapi import APIRouter, Depends

from app.core.security import require_role, verify_session_access
from app.core.state import store
from app.repositories import SlotRepository
from app.services.alert_service import AlertService
from app.services.rule_engine import RuleEngine
from app.services.session_service import SessionService

router = APIRouter(tags=["rules"])
engine = RuleEngine()
alerts = AlertService(store, engine)
sessions = SessionService(store)
slot_repo = SlotRepository(store)


@router.get("/rules")
async def get_rules(claims=Depends(require_role("staff", "doctor", "admin"))):
    return {
        "version": engine.ruleset.get("version"),
        "clinicianReviewed": engine.ruleset.get("clinicianReviewed", False),
        "draft": not engine.ruleset.get("clinicianReviewed", False),
        "rules": engine.ruleset["rules"],
    }


@router.post("/sessions/{session_id}/rules/evaluate")
async def evaluate_session(
    session_id: str,
    claims=Depends(require_role("patient", "staff", "doctor", "admin")),
):
    session = await sessions.require_active(session_id, allow_closed=True)
    verify_session_access(session, claims)
    slot_rows = await slot_repo.get_by_session(session_id, sort_by="ts", direction=1, limit=1000)
    evaluation = await alerts.evaluate_and_persist(
        session,
        slot_rows,
        actor_role=claims.get("role", "patient"),
        actor_id=claims.get("sub"),
    )
    return {"sessionId": session_id, **evaluation}
