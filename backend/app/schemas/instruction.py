from typing import Literal, Any
from pydantic import Field

from app.schemas.common import APIModel


class InstructionDraftRequest(APIModel):
    provider: Literal["rules", "llm"] = "rules"
    transcript: str = Field(min_length=1, max_length=10000)
    context: dict[str, Any] = Field(default_factory=dict)


class InstructionApproveRequest(APIModel):
    cardId: str


class InstructionAckRequest(APIModel):
    status: Literal["understood", "repeat"]
