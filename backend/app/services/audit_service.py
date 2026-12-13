from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from app.models.documents import ttl_expiry
from app.repositories import AuditRepository


class AuditService:
    def __init__(self, store):
        self.repo = AuditRepository(store)

    async def record(
        self,
        *,
        action: str,
        resource_type: str,
        resource_id: str | None = None,
        session_id: str | None = None,
        actor_role: str = "system",
        actor_id: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        doc = {
            "id": str(uuid4()),
            "sessionId": session_id,
            "actorRole": actor_role,
            "actorId": actor_id,
            "action": action,
            "resourceType": resource_type,
            "resourceId": resource_id,
            "details": details or {},
            "ts": now,
            "expiresAt": ttl_expiry(24, now),
        }
        return await self.repo.create(doc)

    async def list_for_session(self, session_id: str, limit: int = 500) -> list[dict[str, Any]]:
        return await self.repo.get_by_session(session_id, sort_by="ts", direction=-1, limit=limit)
