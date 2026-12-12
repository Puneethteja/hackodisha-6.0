from datetime import datetime, timezone
from typing import Any


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def make_event(session_id: str, seq: int, event_type: str, payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "sessionId": session_id,
        "seq": seq,
        "ts": utcnow_iso(),
        "type": event_type,
        "payload": payload,
    }
