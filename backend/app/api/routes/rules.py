from fastapi import APIRouter, Depends

from app.core.state import store
from app.core.security import require_role
from app.core.exceptions import SignalCareError
from app.services.rule_engine import RuleEngine

router = APIRouter(tags=["rules"])
engine = RuleEngine()


@router.get("/rules")
async def get_rules(claims=Depends(require_role("staff", "doctor", "admin"))):
    return {
        "version": engine.ruleset.get("version"),
        "clinicianReviewed": engine.ruleset.get("clinicianReviewed", False),
        "draft": not engine.ruleset.get("clinicianReviewed", False),
        "rules": engine.ruleset["rules"],
    }


@router.post("/sessions/{session_id}/rules/evaluate")
async def evaluate_session(session_id: str, claims=Depends(require_role("patient", "staff", "doctor", "admin"))):
    session = await store.collection("sessions").find_one({"id": session_id})
    if not session:
        raise SignalCareError(404, "SESSION_NOT_FOUND", "Session not found")
    slot_rows = await store.collection("clinical_slots").find({"sessionId": session_id}).to_list(1000)
    confirmed = [slot for slot in slot_rows if slot.get("confirmed") is True]
    state: dict = {
        "signs": [slot["value"].upper() for slot in confirmed if slot["source"] == "sign"],
        "failed_attempts": session.get("failedAttempts", 0),
        "interpreter_button": session.get("interpreterButton", False),
    }
    for slot in confirmed:
        state[slot["name"]] = slot["value"]
    result = engine.evaluate(state)
    alerts = []
    for rule_id in result["fired"]:
        alert_collection = store.collection("emergency_alerts")
        existing = await alert_collection.find_one({"sessionId": session_id, "ruleId": rule_id})
        if not existing:
            alert = {
                "id": f"{session_id}-{rule_id}",
                "sessionId": session_id,
                "ruleId": rule_id,
                "level": next((rule["level"] for rule in engine.ruleset["rules"] if rule["id"] == rule_id), "none"),
                "status": "open",
                "clinicianReviewed": engine.ruleset.get("clinicianReviewed", False),
            }
            await alert_collection.insert_one(alert)
            alerts.append(alert)
    return {"sessionId": session_id, "matched": result, "newAlerts": alerts}
