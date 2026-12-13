from typing import Literal
from pydantic import Field

from app.schemas.common import APIModel


class ConsentRequest(APIModel):
    granted: bool
    scope: str = Field(default="clinical-intake", min_length=1, max_length=100)


class SessionCreate(APIModel):
    patientId: str | None = Field(default=None, max_length=128)
    doctorId: str | None = Field(default=None, max_length=128)
    consent: bool = False
    synthetic: bool = True


class SessionUpdate(APIModel):
    status: Literal["created", "intake", "closed", "expired"] | None = None
    doctorId: str | None = Field(default=None, max_length=128)
    failedAttempts: int | None = Field(default=None, ge=0, le=100)
    interpreterButton: bool | None = None
