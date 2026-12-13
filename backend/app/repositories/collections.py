from __future__ import annotations

import copy
from typing import Any
from pymongo import ReturnDocument

from app.repositories.base import BaseRepository


class UserRepository(BaseRepository):
    collection_name = "users"

    async def get_by_username(self, username: str) -> dict[str, Any] | None:
        doc = await self.collection.find_one({"username": username}, projection={"_id": 0})
        return self._clean(doc)


class SessionRepository(BaseRepository):
    collection_name = "sessions"

    async def allocate_next_seq(self, session_id: str, min_seq: int = 0) -> int:
        doc = await self.collection.find_one_and_update(
            {"id": session_id},
            {"$inc": {"lastSeq": 1}},
            return_document=ReturnDocument.AFTER,
            projection={"_id": 0},
        )
        if not doc:
            return min_seq + 1
        seq = int(doc.get("lastSeq", 1))
        if seq <= min_seq:
            seq = min_seq + 1
            await self.collection.update_one({"id": session_id}, {"$max": {"lastSeq": seq}})
        return seq

    async def advance_seq(self, session_id: str, seq: int) -> None:
        await self.collection.update_one({"id": session_id}, {"$max": {"lastSeq": seq}})


class ConsentRepository(BaseRepository):
    collection_name = "patient_consents"
    strip_ttl_on_read = True

    async def upsert_for_session(self, session_id: str, document: dict[str, Any]) -> dict[str, Any]:
        payload = copy.deepcopy(document)
        await self.collection.update_one({"sessionId": session_id}, {"$set": payload}, upsert=True)
        return self._clean(payload) or {}


class SlotRepository(BaseRepository):
    collection_name = "clinical_slots"
    strip_ttl_on_read = True

    async def upsert_slot(self, session_id: str, slot_id: str, document: dict[str, Any]) -> dict[str, Any]:
        payload = copy.deepcopy(document)
        await self.collection.update_one(
            {"id": slot_id, "sessionId": session_id},
            {"$set": payload},
            upsert=True,
        )
        return self._clean(payload) or {}


class ReportRepository(BaseRepository):
    collection_name = "clinical_reports"
    strip_ttl_on_read = True

    async def get_latest_by_session(self, session_id: str) -> dict[str, Any] | None:
        rows = await self.get_by_session(session_id, sort_by="timestamp", direction=-1, limit=1)
        return rows[0] if rows else None


class EventRepository(BaseRepository):
    collection_name = "communication_events"
    strip_ttl_on_read = True

    async def get_by_seq(self, session_id: str, seq: int) -> dict[str, Any] | None:
        doc = await self.collection.find_one({"sessionId": session_id, "seq": seq}, projection={"_id": 0})
        return self._clean(doc)

    async def list_since(self, session_id: str, since_seq: int = 0, limit: int = 5000) -> list[dict[str, Any]]:
        query: dict[str, Any] = {"sessionId": session_id}
        if since_seq > 0:
            query["seq"] = {"$gt": since_seq}
        rows = await self.collection.find(query, projection={"_id": 0}).sort("seq", 1).limit(limit).to_list(limit)
        return [self._clean(row) for row in rows if row is not None]

    async def max_seq(self, session_id: str) -> int:
        rows = await self.collection.find({"sessionId": session_id}, projection={"_id": 0}).sort("seq", -1).limit(1).to_list(1)
        return int(rows[0]["seq"]) if rows else 0


class InstructionRepository(BaseRepository):
    collection_name = "instruction_cards"
    strip_ttl_on_read = True


class AlertRepository(BaseRepository):
    collection_name = "emergency_alerts"
    strip_ttl_on_read = True

    async def get_by_session_and_rule(self, session_id: str, rule_id: str) -> dict[str, Any] | None:
        doc = await self.collection.find_one(
            {"sessionId": session_id, "ruleId": rule_id},
            projection={"_id": 0},
        )
        return self._clean(doc)


class DoctorNoteRepository(BaseRepository):
    collection_name = "doctor_notes"
    strip_ttl_on_read = True


class AuditRepository(BaseRepository):
    collection_name = "audit_events"
    strip_ttl_on_read = True
