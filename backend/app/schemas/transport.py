from datetime import date
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field


class TransportCreate(BaseModel):
    reference: str
    transport_date: date
    description: str | None = None
    category: str
    amount_ht: Decimal = Field(ge=0)
    customer_id: int


class TransportRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    reference: str
    transport_date: date
    description: str | None
    category: str
    amount_ht: Decimal
    customer_id: int
