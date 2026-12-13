from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException

from app.core.config import get_settings
from app.core.security import create_signed_token, require_role, verify_session_access
from app.core.state import store
from app.schemas.auth import TokenRequest, UserLoginRequest, UserRegisterRequest, WebSocketTicketRequest
from app.services.auth_service import AuthService
from app.services.session_service import SessionService

router = APIRouter(prefix="/auth", tags=["auth"])
auth_service = AuthService(store)
session_service = SessionService(store)
WEBSOCKET_TICKET_TTL_SECONDS = 60


@router.post("/token")
async def issue_development_token(payload: TokenRequest):
    settings = get_settings()
    if settings.is_production or not settings.enable_development_token:
        raise HTTPException(status_code=403, detail="Development token endpoint is disabled")
    if not settings.jwt_secret_key:
        raise HTTPException(status_code=503, detail="JWT_SECRET_KEY is required for authentication")
    token, expires_at = create_signed_token(
        {"sub": payload.subject, "role": payload.role},
        settings.jwt_secret_key,
        timedelta(minutes=settings.jwt_access_token_minutes),
    )
    return {
        "accessToken": token,
        "tokenType": "Bearer",
        "expiresAt": expires_at.isoformat(),
        "expiresIn": settings.jwt_access_token_minutes * 60,
    }


@router.post("/register", status_code=201)
async def register_user(payload: UserRegisterRequest):
    if payload.role != "patient":
        raise HTTPException(status_code=403, detail="Public registration is limited to patient accounts")
    return await auth_service.register_user(
        username=payload.username,
        password=payload.password,
        role="patient",
        display_name=payload.displayName,
    )


@router.post("/login")
async def login_user(payload: UserLoginRequest):
    user = await auth_service.authenticate_user(payload.username, payload.password)
    settings = get_settings()
    if not settings.jwt_secret_key:
        if settings.is_production:
            raise HTTPException(status_code=503, detail="JWT_SECRET_KEY is required for authentication")
        return {"user": user, "accessToken": None, "tokenType": None}
    token, expires_at = create_signed_token(
        {
            "sub": user["id"],
            "username": user["username"],
            "role": user["role"],
        },
        settings.jwt_secret_key,
        timedelta(minutes=settings.jwt_access_token_minutes),
    )
    return {
        "user": user,
        "accessToken": token,
        "tokenType": "Bearer",
        "expiresAt": expires_at.isoformat(),
        "expiresIn": settings.jwt_access_token_minutes * 60,
    }


@router.post("/ws-ticket")
async def create_websocket_ticket(
    payload: WebSocketTicketRequest,
    claims=Depends(require_role("patient", "doctor", "staff", "admin")),
):
    settings = get_settings()
    if not settings.jwt_secret_key:
        raise HTTPException(status_code=503, detail="JWT_SECRET_KEY is required for WebSocket authentication")
    session = await session_service.get(payload.sessionId)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found or expired")
    if not claims.get("sub"):
        raise HTTPException(status_code=403, detail="A user identity is required for WebSocket access")
    verify_session_access(session, claims)
    ticket, expires_at = create_signed_token(
        {
            "sub": claims.get("sub"),
            "role": claims.get("role"),
            "sessionId": payload.sessionId,
            "purpose": "websocket",
        },
        settings.jwt_secret_key,
        timedelta(seconds=WEBSOCKET_TICKET_TTL_SECONDS),
    )
    return {
        "ticket": ticket,
        "expiresAt": expires_at.isoformat(),
        "expiresIn": WEBSOCKET_TICKET_TTL_SECONDS,
    }


@router.get("/me")
async def get_current_claims(claims=Depends(require_role("patient", "doctor", "staff", "admin"))):
    return {"role": claims.get("role"), "subject": claims.get("sub")}
