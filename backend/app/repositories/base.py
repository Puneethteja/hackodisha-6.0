from __future__ import annotations

import copy
from typing import Any

from app.models.documents import sanitize_document


class BaseRepository:
    collection_name: str = ""
    strip_ttl_on_read: bool = False

    def __init__(self, store):
        self.store = store

    @property
    def collection(self):
        return self.store.collection(self.collection_name)

    def _clean(self, doc: dict[str, Any] | None) -> dict[str, Any] | None:
        return sanitize_document(doc, strip_ttl=self.strip_ttl_on_read)

    async def create(self, document: dict[str, Any]) -> dict[str, Any]:
        payload = copy.deepcopy(document)
        await self.collection.insert_one(payload)
        return self._clean(payload) or {}

    async def get_by_id(self, doc_id: str, session_id: str | None = None) -> dict[str, Any] | None:
        query: dict[str, Any] = {"id": doc_id}
        if session_id is not None:
            query["sessionId"] = session_id
        doc = await self.collection.find_one(query, projection={"_id": 0})
        return self._clean(doc)

    async def get_by_session(
        self,
        session_id: str,
        *,
        sort_by: str | None = None,
        direction: int = 1,
        limit: int = 1000,
    ) -> list[dict[str, Any]]:
        cursor = self.collection.find({"sessionId": session_id}, projection={"_id": 0})
        if sort_by:
            cursor = cursor.sort(sort_by, direction)
        rows = await cursor.limit(limit).to_list(limit)
        return [self._clean(row) for row in rows if row is not None]

    async def list(
        self,
        query: dict[str, Any] | None = None,
        *,
        sort_by: str | None = None,
        direction: int = -1,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        cursor = self.collection.find(query or {}, projection={"_id": 0})
        if sort_by:
            cursor = cursor.sort(sort_by, direction)
        rows = await cursor.limit(limit).to_list(limit)
        return [self._clean(row) for row in rows if row is not None]

    async def update(
        self,
        doc_id: str,
        updates: dict[str, Any],
        *,
        session_id: str | None = None,
        upsert: bool = False,
    ) -> dict[str, Any] | None:
        query: dict[str, Any] = {"id": doc_id}
        if session_id is not None:
            query["sessionId"] = session_id
        result = await self.collection.update_one(query, {"$set": copy.deepcopy(updates)}, upsert=upsert)
        if not upsert and getattr(result, "matched_count", 0) == 0:
            return None
        return await self.get_by_id(doc_id, session_id=session_id)

    async def delete(self, doc_id: str, session_id: str | None = None) -> int:
        query: dict[str, Any] = {"id": doc_id}
        if session_id is not None:
            query["sessionId"] = session_id
        result = await self.collection.delete_many(query)
        return int(getattr(result, "deleted_count", 0))
