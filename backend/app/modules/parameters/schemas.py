from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class ParameterRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str
    value: Any
    description: str
    updated_at: datetime
