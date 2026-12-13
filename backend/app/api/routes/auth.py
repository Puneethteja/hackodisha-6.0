from datetime import datetime, timedelta, timezone
import jwt

from fastapi import APIRouter, Depends, HTTPException

from app.core.config import get_settings
from app.core.security import require_role
from app.core.state import store
from app.schemas.auth import TokenRequest, UserLoginRequest, UserRegisterRequest
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])
auth_service = AuthService(store)


@router.post("/token")
async def issue_development_token(payload: TokenRequest):
    settings = get_settings()
    if settings.is_production:
        raise HTTPException(status_code=403, detail="Development token endpoint is disabled in production")
    if not settings.jwt_secret_key:
        raise HTTPException(status_code=503, detail="JWT_SECRET_KEY is required for authentication")
    token = jwt.encode(
        {
            "sub": payload.subject,
            "role": payload.role,
            "exp": datetime.now(timezone.utc) + timedelta(hours=8),
        },
        settings.jwt_secret_key,
        algorithm="HS256",
    )
    return {"accessToken": token, "tokenType": "Bearer"}


@router.post("/register", status_code=201)
async def register_user(payload: UserRegisterRequest):
    return await auth_service.register_user(
        username=payload.username,
        password=payload.password,
        role=payload.role,
        display_name=payload.displayName,
    )


@router.post("/login")
async def login_user(payload: UserLoginRequest):
    user = await auth_service.authenticate_user(payload.username, payload.password)
    settings = get_settings()
    if not settings.jwt_secret_key:
        return {"user": user, "accessToken": None, "tokenType": None}
    token = jwt.encode(
        {
            "sub": user["id"],
            "username": user["username"],
            "role": user["role"],
            "exp": datetime.now(timezone.utc) + timedelta(hours=8),
        },
        settings.jwt_secret_key,
        algorithm="HS256",
    )
    return {"user": user, "accessToken": token, "tokenType": "Bearer"}


@router.get("/me")
async def get_current_claims(claims=Depends(require_role("patient", "doctor", "staff", "admin"))):
    return {"role": claims.get("role"), "subject": claims.get("sub")}
