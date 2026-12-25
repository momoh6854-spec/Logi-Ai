from pydantic import BaseModel, ConfigDict, Field

from app.schemas.customer import CustomerRead


class CustomerGroupCreate(BaseModel):
    name: str


class CustomerGroupRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    is_active: bool


class CustomerGroupDetail(CustomerGroupRead):
    customers: list[CustomerRead] = Field(default_factory=list)
