from datetime import datetime
from typing import Literal
from pydantic import Field

from app.schemas.common import APIModel


class ConsentRequest(APIModel):
    granted: bool
    scope: str = "clinical-intake"


class SessionCreate(APIModel):
    patientId: str | None = None
    doctorId: str | None = None
    consent: bool = False
    synthetic: bool = True


class SessionUpdate(APIModel):
    status: Literal["created", "intake", "closed", "expired"] | None = None
    doctorId: str | None = None
