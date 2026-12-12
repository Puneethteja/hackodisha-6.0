from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4


class SessionService:
    def __init__(self, store):
        self.store = store

    @staticmethod
    def now() -> datetime:
        return datetime.now(timezone.utc)

    async def create(self, data: dict[str, Any]) -> dict[str, Any]:
        now = self.now()
        session = {
            "_id": str(uuid4()),
            "id": str(uuid4()),
            "patientId": data.get("patientId"),
            "doctorId": data.get("doctorId"),
            "consent": {"granted": bool(data.get("consent", False)), "scope": "clinical-intake"},
            "status": "intake" if data.get("consent") else "created",
            "synthetic": bool(data.get("synthetic", True)),
            "createdAt": now,
            "updatedAt": now,
            "expiresAt": now + timedelta(hours=24),
            "lastSeq": 0,
        }
        await self.store.collection("sessions").insert_one(session)
        return session

    async def get(self, session_id: str) -> dict[str, Any] | None:
        session = await self.store.collection("sessions").find_one({"id": session_id})
        if session and session.get("expiresAt") and session["expiresAt"] <= self.now():
            await self.close(session_id, expired=True)
            return None
        return session

    async def list(self, limit: int = 100) -> list[dict[str, Any]]:
        return await (
            self.store.collection("sessions")
            .find({})
            .sort("createdAt", -1)
            .limit(limit)
            .to_list(limit)
        )

    async def update(self, session_id: str, update: dict[str, Any]) -> dict[str, Any] | None:
        update["updatedAt"] = self.now()
        await self.store.collection("sessions").update_one({"id": session_id}, {"$set": update})
        return await self.get(session_id)

    async def close(self, session_id: str, expired: bool = False) -> dict[str, Any] | None:
        status = "expired" if expired else "closed"
        return await self.update(session_id, {"status": status})
