from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field


class ParameterRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str
    value: Any
    description: str
    updated_at: datetime


class ParameterUpdate(BaseModel):
    value: Annotated[Decimal, Field(max_digits=18, decimal_places=8)]
