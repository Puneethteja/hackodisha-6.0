from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from app.core.exceptions import SignalCareError
from app.models.documents import ensure_utc, ttl_expiry
from app.repositories import ConsentRepository, SessionRepository
from app.services.audit_service import AuditService


class SessionService:
    def __init__(self, store):
        self.store = store
        self.repo = SessionRepository(store)
        self.consent_repo = ConsentRepository(store)
        self.audit = AuditService(store)

    @staticmethod
    def now() -> datetime:
        return datetime.now(timezone.utc)

    async def create(self, data: dict[str, Any], *, actor_role: str = "patient", actor_id: str | None = None) -> dict[str, Any]:
        now = self.now()
        session_id = str(uuid4())
        expires_at = ttl_expiry(24, now)
        granted = bool(data.get("consent", False))
        session = {
            "id": session_id,
            "patientId": data.get("patientId"),
            "doctorId": data.get("doctorId"),
            "consent": {
                "granted": granted,
                "scope": "clinical-intake",
                "grantedAt": now.isoformat() if granted else None,
            },
            "status": "intake" if granted else "created",
            "synthetic": bool(data.get("synthetic", True)),
            "failedAttempts": 0,
            "interpreterButton": False,
            "createdAt": now,
            "updatedAt": now,
            "expiresAt": expires_at,
            "lastSeq": 0,
        }
        created = await self.repo.create(session)
        if granted:
            await self.consent_repo.upsert_for_session(
                session_id,
                {
                    "id": str(uuid4()),
                    "sessionId": session_id,
                    "granted": True,
                    "scope": "clinical-intake",
                    "grantedAt": now,
                    "recordedBy": actor_id or actor_role,
                    "expiresAt": expires_at,
                },
            )
        await self.audit.record(
            action="session.created",
            resource_type="session",
            resource_id=session_id,
            session_id=session_id,
            actor_role=actor_role,
            actor_id=actor_id,
            details={"synthetic": created["synthetic"], "status": created["status"]},
        )
        return created

    async def get(self, session_id: str) -> dict[str, Any] | None:
        session = await self.repo.get_by_id(session_id)
        if not session:
            return None
        expires_at = ensure_utc(session.get("expiresAt"))
        if expires_at and expires_at <= self.now():
            if session.get("status") != "expired":
                await self.repo.update(session_id, {"status": "expired", "updatedAt": self.now()})
            return None
        return session

    async def require_active(self, session_id: str, *, allow_closed: bool = True) -> dict[str, Any]:
        session = await self.get(session_id)
        if not session:
            raise SignalCareError(404, "SESSION_NOT_FOUND", "Session not found or expired")
        if not allow_closed and session.get("status") in {"closed", "expired"}:
            raise SignalCareError(409, "SESSION_CLOSED", f"Session is {session['status']} and cannot be modified")
        return session

    async def list(self, limit: int = 100) -> list[dict[str, Any]]:
        rows = await self.repo.list({}, sort_by="createdAt", direction=-1, limit=limit)
        now = self.now()
        active: list[dict[str, Any]] = []
        for row in rows:
            expires_at = ensure_utc(row.get("expiresAt"))
            if expires_at and expires_at <= now:
                continue
            active.append(row)
        return active

    async def update(
        self,
        session_id: str,
        update: dict[str, Any],
        *,
        actor_role: str = "staff",
        actor_id: str | None = None,
    ) -> dict[str, Any] | None:
        existing = await self.get(session_id)
        if not existing:
            return None
        updates = dict(update)
        updates["updatedAt"] = self.now()
        updated = await self.repo.update(session_id, updates)
        if updated:
            await self.audit.record(
                action="session.updated",
                resource_type="session",
                resource_id=session_id,
                session_id=session_id,
                actor_role=actor_role,
                actor_id=actor_id,
                details={"fields": sorted(update.keys())},
            )
        return updated

    async def record_consent(
        self,
        session_id: str,
        *,
        granted: bool,
        scope: str = "clinical-intake",
        actor_role: str = "patient",
        actor_id: str | None = None,
    ) -> dict[str, Any] | None:
        session = await self.get(session_id)
        if not session:
            return None
        now = self.now()
        expires_at = ensure_utc(session.get("expiresAt")) or ttl_expiry(24, now)
        await self.consent_repo.upsert_for_session(
            session_id,
            {
                "id": str(uuid4()),
                "sessionId": session_id,
                "granted": granted,
                "scope": scope,
                "grantedAt": now,
                "recordedBy": actor_id or actor_role,
                "expiresAt": expires_at,
            },
        )
        new_status = "intake" if granted else "created"
        if session.get("status") in {"closed", "expired"}:
            new_status = session["status"]
        updated = await self.repo.update(
            session_id,
            {
                "consent": {"granted": granted, "scope": scope, "grantedAt": now.isoformat()},
                "status": new_status,
                "updatedAt": now,
            },
        )
        await self.audit.record(
            action="session.consent_recorded",
            resource_type="patient_consent",
            resource_id=session_id,
            session_id=session_id,
            actor_role=actor_role,
            actor_id=actor_id,
            details={"granted": granted, "scope": scope},
        )
        return updated

    async def get_status(self, session_id: str) -> dict[str, Any] | None:
        session = await self.get(session_id)
        if not session:
            return None
        return {
            "sessionId": session["id"],
            "status": session["status"],
            "consent": session["consent"],
            "synthetic": session.get("synthetic", True),
            "lastSeq": session.get("lastSeq", 0),
            "createdAt": session["createdAt"],
            "updatedAt": session["updatedAt"],
            "expiresAt": session["expiresAt"],
        }

    async def close(
        self,
        session_id: str,
        *,
        expired: bool = False,
        actor_role: str = "staff",
        actor_id: str | None = None,
    ) -> dict[str, Any] | None:
        existing = await self.repo.get_by_id(session_id)
        if not existing:
            return None
        status = "expired" if expired else "closed"
        now = self.now()
        updated = await self.repo.update(session_id, {"status": status, "closedAt": now, "updatedAt": now})
        await self.audit.record(
            action=f"session.{status}",
            resource_type="session",
            resource_id=session_id,
            session_id=session_id,
            actor_role=actor_role,
            actor_id=actor_id,
            details={"status": status},
        )
        return None if expired else updated
