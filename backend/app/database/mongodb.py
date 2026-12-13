from __future__ import annotations

import copy
from datetime import datetime, timezone
from typing import Any

from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import ReturnDocument


def _matches_condition(value: Any, condition: Any) -> bool:
    if isinstance(condition, dict):
        for op, target in condition.items():
            if op == "$gt":
                if value is None or not (value > target):
                    return False
            elif op == "$gte":
                if value is None or not (value >= target):
                    return False
            elif op == "$lt":
                if value is None or not (value < target):
                    return False
            elif op == "$lte":
                if value is None or not (value <= target):
                    return False
            elif op == "$ne":
                if value == target:
                    return False
            elif op == "$in":
                if value not in target:
                    return False
            else:
                if value != condition:
                    return False
        return True
    return value == condition


def _matches_query(row: dict[str, Any], query: dict[str, Any]) -> bool:
    return all(_matches_condition(row.get(k), v) for k, v in query.items())


def _apply_projection(row: dict[str, Any], projection: dict[str, int] | None) -> dict[str, Any]:
    doc = copy.deepcopy(row)
    if not projection:
        return doc
    if projection.get("_id") == 0:
        doc.pop("_id", None)
    return doc


def _sort_key(value: Any) -> tuple[int, Any]:
    if value is None:
        return (0, "")
    if isinstance(value, datetime):
        dt = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
        return (1, dt.timestamp())
    if isinstance(value, (int, float)):
        return (1, float(value))
    return (1, str(value))


class _MemoryCursor:
    def __init__(self, rows: list[dict[str, Any]]):
        self.rows = rows

    def sort(self, key: str, direction: int = 1):
        self.rows.sort(key=lambda row: _sort_key(row.get(key)), reverse=direction < 0)
        return self

    def limit(self, count: int):
        self.rows = self.rows[:count]
        return self

    async def to_list(self, length: int):
        return copy.deepcopy(self.rows[:length])


class _MemoryCollection:
    def __init__(self, name: str):
        self.name = name
        self.rows: list[dict[str, Any]] = []

    async def insert_one(self, document: dict[str, Any]):
        row = copy.deepcopy(document)
        self.rows.append(row)
        return type("InsertResult", (), {"inserted_id": row.get("_id")})()

    async def find_one(self, query: dict[str, Any], projection: dict[str, int] | None = None):
        for row in self.rows:
            if _matches_query(row, query):
                return _apply_projection(row, projection)
        return None

    def find(self, query: dict[str, Any], projection: dict[str, int] | None = None):
        rows = [_apply_projection(row, projection) for row in self.rows if _matches_query(row, query)]
        return _MemoryCursor(rows)

    def _apply_update(self, row: dict[str, Any], update: dict[str, Any]) -> None:
        if "$set" in update:
            row.update(copy.deepcopy(update["$set"]))
        if "$push" in update:
            for key, value in update["$push"].items():
                row.setdefault(key, []).append(copy.deepcopy(value))
        if "$inc" in update:
            for key, value in update["$inc"].items():
                row[key] = row.get(key, 0) + value
        if "$max" in update:
            for key, value in update["$max"].items():
                current = row.get(key)
                if current is None or value > current:
                    row[key] = copy.deepcopy(value)

    async def update_one(self, query: dict[str, Any], update: dict[str, Any], upsert: bool = False):
        for row in self.rows:
            if _matches_query(row, query):
                self._apply_update(row, update)
                return type("UpdateResult", (), {"matched_count": 1, "modified_count": 1})()
        if upsert:
            document = {k: v for k, v in copy.deepcopy(query).items() if not isinstance(v, dict)}
            self._apply_update(document, update)
            self.rows.append(document)
            return type("UpdateResult", (), {"matched_count": 0, "modified_count": 1})()
        return type("UpdateResult", (), {"matched_count": 0, "modified_count": 0})()

    async def find_one_and_update(
        self,
        query: dict[str, Any],
        update: dict[str, Any],
        return_document: Any = ReturnDocument.AFTER,
        projection: dict[str, int] | None = None,
    ):
        for row in self.rows:
            if _matches_query(row, query):
                before = _apply_projection(row, projection)
                self._apply_update(row, update)
                after = _apply_projection(row, projection)
                return after if return_document == ReturnDocument.AFTER else before
        return None

    async def delete_many(self, query: dict[str, Any]):
        before = len(self.rows)
        self.rows[:] = [row for row in self.rows if not _matches_query(row, query)]
        return type("DeleteResult", (), {"deleted_count": before - len(self.rows)})()

    async def create_index(self, *args, **kwargs):
        return "memory-index"


class MongoStore:
    def __init__(self, uri: str, database: str):
        self.uri = uri
        self.database_name = database
        self.client: AsyncIOMotorClient | None = None
        self.db = None
        self._memory: dict[str, _MemoryCollection] = {}
        self.last_error: str | None = None

    async def start(self):
        if not self.uri:
            self.last_error = "MONGODB_URI not configured"
            return
        try:
            self.client = AsyncIOMotorClient(
                self.uri,
                maxPoolSize=25,
                minPoolSize=1,
                serverSelectionTimeoutMS=5000,
                connectTimeoutMS=5000,
                tz_aware=True,
            )
            await self.client.admin.command("ping")
            self.db = self.client[self.database_name]
            await self.ensure_indexes()
            self.last_error = None
        except Exception as exc:
            self.last_error = type(exc).__name__
            if self.client:
                self.client.close()
                self.client = None
            self.db = None
            raise

    async def stop(self):
        if self.client:
            self.client.close()
            self.client = None
            self.db = None

    async def ping(self) -> bool:
        if self.client is None or self.db is None:
            return False
        try:
            await self.client.admin.command("ping")
            return True
        except Exception as exc:
            self.last_error = type(exc).__name__
            return False

    def collection(self, name: str):
        if self.db is not None:
            return self.db[name]
        return self._memory.setdefault(name, _MemoryCollection(name))

    async def ensure_indexes(self):
        indexes: dict[str, list[tuple[list[tuple[str, int]], dict[str, Any]]]] = {
            "users": [
                ([("id", 1)], {"unique": True, "name": "user_id_unique"}),
                ([("username", 1)], {"unique": True, "name": "username_unique"}),
            ],
            "sessions": [
                ([("id", 1)], {"unique": True, "name": "session_id_unique"}),
                ([("expiresAt", 1)], {"expireAfterSeconds": 0, "name": "ttl_expiration"}),
                ([("status", 1), ("createdAt", -1)], {"name": "session_status_created"}),
            ],
            "patient_consents": [
                ([("sessionId", 1)], {"unique": True, "name": "consent_session_unique"}),
                ([("expiresAt", 1)], {"expireAfterSeconds": 0, "name": "consent_ttl_expiration"}),
            ],
            "clinical_slots": [
                ([("id", 1)], {"unique": True, "name": "slot_id_unique"}),
                ([("sessionId", 1), ("ts", 1)], {"name": "session_slots"}),
                ([("expiresAt", 1)], {"expireAfterSeconds": 0, "name": "slots_ttl_expiration"}),
            ],
            "clinical_reports": [
                ([("id", 1)], {"unique": True, "name": "report_id_unique"}),
                ([("sessionId", 1), ("timestamp", -1)], {"name": "session_reports"}),
                ([("expiresAt", 1)], {"expireAfterSeconds": 0, "name": "reports_ttl_expiration"}),
            ],
            "communication_events": [
                ([("sessionId", 1), ("seq", 1)], {"unique": True, "name": "session_sequence"}),
                ([("expiresAt", 1)], {"expireAfterSeconds": 0, "name": "events_ttl_expiration"}),
            ],
            "instruction_cards": [
                ([("id", 1)], {"unique": True, "name": "card_id_unique"}),
                ([("sessionId", 1), ("createdAt", 1)], {"name": "session_cards"}),
                ([("expiresAt", 1)], {"expireAfterSeconds": 0, "name": "cards_ttl_expiration"}),
            ],
            "emergency_alerts": [
                ([("id", 1)], {"unique": True, "name": "alert_id_unique"}),
                ([("sessionId", 1), ("ruleId", 1)], {"unique": True, "name": "session_rule_unique"}),
                ([("expiresAt", 1)], {"expireAfterSeconds": 0, "name": "alerts_ttl_expiration"}),
            ],
            "doctor_notes": [
                ([("id", 1)], {"unique": True, "name": "note_id_unique"}),
                ([("sessionId", 1), ("createdAt", 1)], {"name": "session_notes"}),
                ([("expiresAt", 1)], {"expireAfterSeconds": 0, "name": "notes_ttl_expiration"}),
            ],
            "audit_events": [
                ([("id", 1)], {"unique": True, "name": "audit_id_unique"}),
                ([("sessionId", 1), ("ts", -1)], {"name": "session_audit"}),
                ([("expiresAt", 1)], {"expireAfterSeconds": 0, "name": "audit_ttl_expiration"}),
            ],
        }
        for name, specs in indexes.items():
            collection = self.collection(name)
            for keys, options in specs:
                await collection.create_index(keys, **options)

    @property
    def persistent(self) -> bool:
        return self.db is not None
