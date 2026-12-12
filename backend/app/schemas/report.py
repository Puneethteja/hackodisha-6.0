from datetime import datetime
from typing import Literal
from app.schemas.common import APIModel


class ReportReview(APIModel):
    status: Literal["draft", "reviewed", "closed"] = "reviewed"
