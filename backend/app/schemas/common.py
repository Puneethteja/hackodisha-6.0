from pydantic import BaseModel, ConfigDict, Field
from typing import Any
from datetime import datetime


class APIModel(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)
