from datetime import datetime
from typing import Any
from pydantic import Field

from app.schemas.common import APIModel


class CommunicationEvent(APIModel):
    sessionId: str
    seq: int = Field(ge=1)
    ts: datetime
    type: str = Field(min_length=1, max_length=100)
    payload: dict[str, Any] = Field(default_factory=dict)
