from typing import Literal
from pydantic import Field

from app.schemas.common import APIModel


class TokenRequest(APIModel):
    role: Literal["patient", "doctor", "staff", "admin"]
    subject: str = Field(default="signalcare-demo", min_length=1, max_length=128)


class UserRegisterRequest(APIModel):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=8, max_length=128)
    role: Literal["patient", "doctor", "staff", "admin"]
    displayName: str | None = Field(default=None, max_length=120)


class UserLoginRequest(APIModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class WebSocketTicketRequest(APIModel):
    sessionId: str = Field(min_length=1, max_length=128)
