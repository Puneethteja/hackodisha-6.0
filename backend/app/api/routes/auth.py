from datetime import datetime, timedelta, timezone
import jwt

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.core.config import get_settings

router = APIRouter(prefix="/auth", tags=["auth"])


class TokenRequest(BaseModel):
    role: str
    subject: str = "signalcare-demo"


@router.post("/token")
async def issue_development_token(payload: TokenRequest):
    settings = get_settings()
    if payload.role not in {"patient", "doctor", "staff", "admin"}:
        raise HTTPException(status_code=422, detail="Invalid role")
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
