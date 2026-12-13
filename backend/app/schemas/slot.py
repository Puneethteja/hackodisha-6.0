from datetime import datetime
from pydantic import Field
from typing import Literal, Any

from app.schemas.common import APIModel


class SlotCreate(APIModel):
    name: str = Field(min_length=1, max_length=100)
    value: Any
    source: Literal["sign", "tap"] = "tap"
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    confirmed: bool = False
    ts: datetime | None = None


class SlotUpdate(APIModel):
    value: Any | None = None
    confirmed: bool | None = None
    source: Literal["sign", "tap"] | None = None
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)


class SlotConfirmRequest(APIModel):
    confirmed: bool = True
    value: Any | None = None
    source: Literal["sign", "tap"] | None = None
