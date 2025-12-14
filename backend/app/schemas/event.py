from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from app.models.enums import EventType


class EventCreate(BaseModel):
    place_id: int
    type: EventType


class EventResponse(BaseModel):
    id: int
    user_id: Optional[int]
    place_id: int
    type: EventType
    ts: datetime

    class Config:
        from_attributes = True




