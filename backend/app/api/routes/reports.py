from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends

from app.core.state import store
from app.core.security import require_role
from app.core.exceptions import SignalCareError
from app.schemas.report import ReportReview
from app.services.rule_engine import RuleEngine
from app.services.report_builder import ReportBuilder
from app.websocket.manager import manager
from app.websocket.events import make_event

router = APIRouter(prefix="/sessions", tags=["reports"])
engine = RuleEngine()
builder = ReportBuilder()


async def _session_state(session_id: str):
    session = await store.collection("sessions").find_one({"id": session_id})
    if not session:
        raise SignalCareError(404, "SESSION_NOT_FOUND", "Session not found")
    slot_rows = await store.collection("clinical_slots").find({"sessionId": session_id}).to_list(1000)
    confirmed = [slot for slot in slot_rows if slot.get("confirmed") is True]
    state = {
        "signs": [str(slot["value"]).upper() for slot in confirmed if slot["source"] == "sign"],
        "failed_attempts": session.get("failedAttempts", 0),
        "interpreter_button": session.get("interpreterButton", False),
    }
    for slot in confirmed:
        state[slot["name"]] = slot["value"]
    return session, slot_rows, engine.evaluate(state)


@router.post("/{session_id}/report")
async def generate_report(session_id: str, claims=Depends(require_role("staff", "doctor", "admin"))):
    session, slots, rule_result = await _session_state(session_id)
    report = builder.build(session, slots, rule_result)
    report.update({
        "id": str(uuid4()),
        "sessionId": session_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })
    await store.collection("clinical_reports").insert_one(report)
    await manager.broadcast(session_id, make_event(session_id, session.get("lastSeq", 0) + 1, "report.generated", {"reportId": report["id"]}))
    return report


@router.get("/{session_id}/report")
async def get_report(session_id: str, claims=Depends(require_role("staff", "doctor", "admin"))):
    report = await store.collection("clinical_reports").find({"sessionId": session_id}).sort("timestamp", -1).limit(1).to_list(1)
    if not report:
        raise SignalCareError(404, "REPORT_NOT_FOUND", "Report not found")
    return report[0]


@router.post("/{session_id}/report/review")
async def review_report(session_id: str, payload: ReportReview, claims=Depends(require_role("doctor", "admin"))):
    report = await store.collection("clinical_reports").find({"sessionId": session_id}).sort("timestamp", -1).limit(1).to_list(1)
    if not report:
        raise SignalCareError(404, "REPORT_NOT_FOUND", "Report not found")
    await store.collection("clinical_reports").update_one(
        {"id": report[0]["id"]},
        {"$set": {"reviewStatus": payload.status, "reviewedAt": datetime.now(timezone.utc).isoformat()}},
    )
    return await store.collection("clinical_reports").find_one({"id": report[0]["id"]})


@router.post("/{session_id}/report/readout")
async def report_readout(session_id: str, claims=Depends(require_role("doctor", "admin"))):
    report = await store.collection("clinical_reports").find({"sessionId": session_id}).sort("timestamp", -1).limit(1).to_list(1)
    if not report:
        raise SignalCareError(404, "REPORT_NOT_FOUND", "Report not found")
    summary = report[0].get("confirmedClinicalSummary", {})
    text_parts = ["Clinical intake summary."]
    if summary.get("location"):
        text_parts.append(f"Location: {summary['location']}.")
    if summary.get("severity") is not None:
        text_parts.append(f"Severity: {summary['severity']}.")
    if summary.get("duration"):
        text_parts.append(f"Duration: {summary['duration']}.")
    text_parts.append("This is a communication aid, not a diagnosis.")
    return {"sessionId": session_id, "text": " ".join(text_parts), "synthetic": False}
