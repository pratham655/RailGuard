from typing import Optional
from pydantic import BaseModel, Field


class SavedPlaceCreate(BaseModel):
    id: str = Field(..., min_length=1, max_length=120)
    title: str = Field(..., min_length=1, max_length=200)
    station_code: str = Field(..., min_length=1, max_length=16)
    category: str = Field(..., min_length=1, max_length=60)
    summary: Optional[str] = Field(default=None, max_length=1000)


class SavedPlaceRecord(BaseModel):
    id: str
    user_id: str
    title: str
    station_code: str
    category: str
    summary: Optional[str] = None
    saved_at_utc: str
