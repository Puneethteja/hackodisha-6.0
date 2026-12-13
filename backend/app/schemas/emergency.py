from typing import Literal
from pydantic import Field

from app.schemas.common import APIModel


class AlertAckRequest(APIModel):
    status: Literal["acknowledged", "resolved"] = "acknowledged"
    note: str | None = Field(default=None, max_length=500)
