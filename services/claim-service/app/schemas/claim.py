from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CurrentUser(BaseModel):
    id: int
    username: str
    role: str


class ClaimCreate(BaseModel):
    item_id: int = Field(ge=1)
    message: str = Field(min_length=5, max_length=1000)


class ClaimResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    item_id: int
    claimant_id: int
    message: str
    status: str
    created_at: datetime
    updated_at: datetime
