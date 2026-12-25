from pydantic import BaseModel, ConfigDict


class CustomerCreate(BaseModel):
    name: str
    code: str | None = None
    email: str | None = None


class CustomerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str | None
    email: str | None
    is_active: bool
    group_id: int | None = None

