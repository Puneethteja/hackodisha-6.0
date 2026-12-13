from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from app.models.documents import ensure_utc, ttl_expiry
from app.repositories import DoctorNoteRepository
from app.services.audit_service import AuditService
from app.services.event_service import EventService
from app.services.session_service import SessionService


class DoctorNoteService:
    def __init__(self, store):
        self.store = store
        self.repo = DoctorNoteRepository(store)
        self.sessions = SessionService(store)
        self.events = EventService(store)
        self.audit = AuditService(store)

    async def add_note(
        self,
        session_id: str,
        content: str,
        *,
        actor_role: str = "doctor",
        actor_id: str | None = None,
    ) -> dict[str, Any]:
        session = await self.sessions.require_active(session_id, allow_closed=True)
        now = datetime.now(timezone.utc)
        expires_at = ensure_utc(session.get("expiresAt")) or ttl_expiry(24, now)
        doc = {
            "id": str(uuid4()),
            "sessionId": session_id,
            "authorId": actor_id,
            "authorRole": actor_role,
            "content": content.strip(),
            "createdAt": now,
            "updatedAt": now,
            "expiresAt": expires_at,
        }
        created = await self.repo.create(doc)
        created.pop("expiresAt", None)
        await self.audit.record(
            action="doctor_note.created",
            resource_type="doctor_note",
            resource_id=created["id"],
            session_id=session_id,
            actor_role=actor_role,
            actor_id=actor_id,
        )
        await self.events.publish_server_event(
            session_id,
            "note.added",
            {"noteId": created["id"]},
            expires_at=expires_at,
        )
        return created

    async def list_notes(self, session_id: str) -> list[dict[str, Any]]:
        await self.sessions.require_active(session_id, allow_closed=True)
        return await self.repo.get_by_session(session_id, sort_by="createdAt", direction=1, limit=500)
