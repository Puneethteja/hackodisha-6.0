from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from app.core.exceptions import SignalCareError
from app.core.security import hash_password, verify_password
from app.repositories import UserRepository
from app.services.audit_service import AuditService


class AuthService:
    def __init__(self, store):
        self.repo = UserRepository(store)
        self.audit = AuditService(store)

    async def register_user(
        self,
        *,
        username: str,
        password: str,
        role: str,
        display_name: str | None = None,
    ) -> dict[str, Any]:
        normalized = username.strip().lower()
        existing = await self.repo.get_by_username(normalized)
        if existing:
            raise SignalCareError(409, "USER_EXISTS", "Username is already registered")
        now = datetime.now(timezone.utc)
        user_doc = {
            "id": str(uuid4()),
            "username": normalized,
            "role": role,
            "passwordHash": hash_password(password),
            "displayName": display_name or normalized,
            "active": True,
            "createdAt": now,
            "updatedAt": now,
        }
        created = await self.repo.create(user_doc)
        await self.audit.record(
            action="user.registered",
            resource_type="user",
            resource_id=created["id"],
            actor_role=role,
            actor_id=created["id"],
            details={"username": normalized, "role": role},
        )
        return self.public_user(created)

    async def authenticate_user(self, username: str, password: str) -> dict[str, Any]:
        normalized = username.strip().lower()
        user = await self.repo.get_by_username(normalized)
        if not user or not user.get("active", True) or not verify_password(password, user.get("passwordHash", "")):
            raise SignalCareError(401, "INVALID_CREDENTIALS", "Invalid username or password")
        return self.public_user(user)

    async def get_user(self, user_id: str) -> dict[str, Any] | None:
        user = await self.repo.get_by_id(user_id)
        return self.public_user(user) if user else None

    @staticmethod
    def public_user(user: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": user["id"],
            "username": user["username"],
            "role": user["role"],
            "displayName": user.get("displayName"),
            "active": user.get("active", True),
            "createdAt": user.get("createdAt"),
            "updatedAt": user.get("updatedAt"),
        }
