from __future__ import annotations

import hashlib
import hmac
import secrets
from typing import Any

from fastapi import Header, HTTPException, WebSocket
import jwt

from app.core.config import get_settings


ALLOWED_ROLES = {"patient", "doctor", "staff", "admin"}


def hash_password(password: str, salt: str | None = None) -> str:
    used_salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), used_salt.encode("utf-8"), 100_000).hex()
    return f"{used_salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    if "$" not in stored_hash:
        return False
    salt, expected = stored_hash.split("$", 1)
    candidate = hash_password(password, salt).split("$", 1)[1]
    return hmac.compare_digest(candidate, expected)


def decode_bearer_token(authorization: str | None, secret_key: str) -> dict[str, Any]:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Bearer authentication required")
    token = authorization.removeprefix("Bearer ").strip()
    if not token:
        raise HTTPException(status_code=401, detail="Bearer authentication required")
    try:
        return jwt.decode(token, secret_key, algorithms=["HS256"])
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired token") from exc


def require_role(*roles: str):
    allowed = {r.lower() for r in roles}

    async def dependency(
        authorization: str | None = Header(default=None),
        x_role: str | None = Header(default=None, alias="X-Role"),
    ) -> dict[str, Any]:
        settings = get_settings()
        if settings.jwt_secret_key:
            claims = decode_bearer_token(authorization, settings.jwt_secret_key)
            role = str(claims.get("role", "")).lower()
            if role not in allowed:
                raise HTTPException(status_code=403, detail="Insufficient role")
            return claims

        if settings.is_production:
            raise HTTPException(status_code=503, detail="JWT_SECRET_KEY is required in production")

        role = (x_role or "staff").lower()
        if role not in ALLOWED_ROLES or role not in allowed:
            raise HTTPException(status_code=403, detail="Insufficient role")
        return {"role": role, "sub": None}

    return dependency


def verify_session_access(session: dict[str, Any], claims: dict[str, Any]) -> None:
    role = str(claims.get("role", "")).lower()
    sub = claims.get("sub")
    if not sub or sub == "signalcare-demo":
        return
    if role == "patient" and session.get("patientId") and session["patientId"] != sub:
        raise HTTPException(status_code=403, detail="Patients cannot access unrelated sessions")
    if role == "doctor" and session.get("doctorId") and session["doctorId"] != sub:
        raise HTTPException(status_code=403, detail="Doctors cannot access unassigned patient sessions")


def verify_websocket_auth(websocket: WebSocket) -> dict[str, Any]:
    settings = get_settings()
    token = websocket.query_params.get("token")
    auth_header = websocket.headers.get("authorization")
    if settings.jwt_secret_key:
        raw_token = token or (auth_header.removeprefix("Bearer ").strip() if auth_header and auth_header.startswith("Bearer ") else None)
        if not raw_token:
            raise HTTPException(status_code=401, detail="WebSocket authentication required")
        try:
            claims = jwt.decode(raw_token, settings.jwt_secret_key, algorithms=["HS256"])
        except jwt.PyJWTError as exc:
            raise HTTPException(status_code=401, detail="Invalid or expired WebSocket token") from exc
        role = str(claims.get("role", "")).lower()
        if role not in ALLOWED_ROLES:
            raise HTTPException(status_code=403, detail="Insufficient role")
        return claims

    if settings.is_production:
        raise HTTPException(status_code=503, detail="JWT_SECRET_KEY is required in production")

    role = (websocket.query_params.get("role") or websocket.headers.get("x-role") or "staff").lower()
    if role not in ALLOWED_ROLES:
        raise HTTPException(status_code=403, detail="Insufficient role")
    return {"role": role, "sub": None}
