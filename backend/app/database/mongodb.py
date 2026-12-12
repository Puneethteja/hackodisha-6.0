from __future__ import annotations

import copy
from datetime import datetime, timedelta, timezone
from typing import Any

from motor.motor_asyncio import AsyncIOMotorClient


class _MemoryCursor:
    def __init__(self, rows: list[dict[str, Any]]):
        self.rows = rows

    def sort(self, key: str, direction: int = 1):
        self.rows.sort(key=lambda row: row.get(key), reverse=direction < 0)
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

    async def find_one(self, query: dict[str, Any]):
        for row in self.rows:
            if all(row.get(k) == v for k, v in query.items()):
                return copy.deepcopy(row)
        return None

    def find(self, query: dict[str, Any]):
        rows = [copy.deepcopy(row) for row in self.rows if all(row.get(k) == v for k, v in query.items())]
        return _MemoryCursor(rows)

    async def update_one(self, query: dict[str, Any], update: dict[str, Any], upsert: bool = False):
        for index, row in enumerate(self.rows):
            if all(row.get(k) == v for k, v in query.items()):
                if "$set" in update:
                    row.update(copy.deepcopy(update["$set"]))
                if "$push" in update:
                    for key, value in update["$push"].items():
                        row.setdefault(key, []).append(copy.deepcopy(value))
                if "$inc" in update:
                    for key, value in update["$inc"].items():
                        row[key] = row.get(key, 0) + value
                return type("UpdateResult", (), {"matched_count": 1, "modified_count": 1})()
        if upsert:
            document = copy.deepcopy(query)
            document.update(copy.deepcopy(update.get("$set", {})))
            self.rows.append(document)
            return type("UpdateResult", (), {"matched_count": 0, "modified_count": 1})()
        return type("UpdateResult", (), {"matched_count": 0, "modified_count": 0})()

    async def delete_many(self, query: dict[str, Any]):
        before = len(self.rows)
        self.rows[:] = [row for row in self.rows if not all(row.get(k) == v for k, v in query.items())]
        return type("DeleteResult", (), {"deleted_count": before - len(self.rows)})()

    async def create_index(self, *args, **kwargs):
        return "memory-index"


class MongoStore:
    def __init__(self, uri: str, database: str):
        self.uri = uri
        self.database_name = database
        self.client: AsyncIOMotorClient | None = None
        self.db = None
        self._memory = {}

    async def start(self):
        if not self.uri:
            return
        self.client = AsyncIOMotorClient(
            self.uri,
            serverSelectionTimeoutMS=5000,
            connectTimeoutMS=5000,
        )
        await self.client.admin.command("ping")
        self.db = self.client[self.database_name]
        await self.ensure_indexes()

    async def stop(self):
        if self.client:
            self.client.close()

    def collection(self, name: str):
        if self.db is not None:
            return self.db[name]
        return self._memory.setdefault(name, _MemoryCollection(name))

    async def ensure_indexes(self):
        indexes = {
            "sessions": [([("expiresAt", 1)], {"expireAfterSeconds": 0, "name": "ttl_expiration"})],
            "clinical_slots": [([("sessionId", 1)], {"name": "session_slots"})],
            "clinical_reports": [([("sessionId", 1)], {"name": "session_reports"})],
            "communication_events": [([("sessionId", 1), ("seq", 1)], {"unique": True, "name": "session_sequence"})],
            "instruction_cards": [([("sessionId", 1)], {"name": "session_cards"})],
            "emergency_alerts": [([("sessionId", 1), ("ruleId", 1)], {"unique": True, "name": "session_rule_unique"})],
            "users": [([("username", 1)], {"unique": True, "name": "username_unique"})],
        }
        for name, specs in indexes.items():
            collection = self.collection(name)
            for keys, options in specs:
                await collection.create_index(keys, **options)

    @property
    def persistent(self) -> bool:
        return self.db is not None
