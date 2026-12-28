from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Category = Literal[
    "Electronics",
    "Documents",
    "Keys",
    "Wallet",
    "Clothing",
    "Bag",
    "Books",
    "ID Card",
    "Other",
]
ItemType = Literal["LOST", "FOUND"]
ItemStatus = Literal["OPEN", "RESOLVED"]


class CurrentUser(BaseModel):
    id: int
    username: str
    role: str


class ItemCreate(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    description: str = Field(min_length=5, max_length=2000)
    category: Category
    type: ItemType
    location: str = Field(min_length=2, max_length=120)
    event_date: date


class ItemUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=120)
    description: str | None = Field(default=None, min_length=5, max_length=2000)
    category: Category | None = None
    location: str | None = Field(default=None, min_length=2, max_length=120)
    event_date: date | None = None


class ItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    category: str
    type: str
    location: str
    event_date: date
    status: str
    reporter_id: int
    created_at: datetime
    updated_at: datetime
