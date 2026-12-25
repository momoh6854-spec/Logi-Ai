from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class TransportStageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    row_number: int | None
    stage_number: int

    pickup_company: str | None
    pickup_address: str | None
    pickup_city: str | None

    delivery_company: str | None
    delivery_address: str | None
    delivery_city: str | None


class TransportCreate(BaseModel):
    reference: str = Field(min_length=1, max_length=100)
    transport_date: date | None = None
    description: str | None = None
    category: str | None = None
    amount_ht: Decimal | None = Field(default=None, ge=0)
    customer_id: int | None = None
    status: str | None = None


class TransportRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    reference: str
    import_batch_id: int | None
    transport_date: date | None
    description: str | None
    category: str | None
    amount_ht: Decimal | None
    customer_id: int | None
    status: str | None
    needs_review: bool
    validation_errors: str | None

    stages: list[TransportStageRead] = []
