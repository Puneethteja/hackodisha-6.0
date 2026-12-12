from fastapi import Header, HTTPException
import jwt

from app.core.config import get_settings


ALLOWED_ROLES = {"patient", "doctor", "staff", "admin"}


def require_role(*roles: str):
    async def dependency(
        authorization: str | None = Header(default=None),
        x_role: str | None = Header(default=None, alias="X-Role"),
    ):
        settings = get_settings()
        if settings.jwt_secret_key:
            if not authorization or not authorization.startswith("Bearer "):
                raise HTTPException(status_code=401, detail="Bearer authentication required")
            try:
                claims = jwt.decode(
                    authorization.removeprefix("Bearer ").strip(),
                    settings.jwt_secret_key,
                    algorithms=["HS256"],
                )
            except jwt.PyJWTError:
                raise HTTPException(status_code=401, detail="Invalid or expired token")
            role = str(claims.get("role", "")).lower()
            if role not in roles:
                raise HTTPException(status_code=403, detail="Insufficient role")
            return claims

        role = (x_role or "staff").lower()
        if role not in ALLOWED_ROLES:
            raise HTTPException(status_code=403, detail="Insufficient role")
        if role not in roles and "admin" not in roles:
            raise HTTPException(status_code=403, detail="Insufficient role")
        return {"role": role}

    return dependency
