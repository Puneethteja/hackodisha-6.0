from pydantic import Field

from app.schemas.common import APIModel


class DoctorNoteCreate(APIModel):
    content: str = Field(min_length=1, max_length=5000)
