from pydantic import BaseModel
from typing import Optional
from datetime import datetime
from app.models.enums import ModerationStatus, ModerationEntityType


class ModerationQueueResponse(BaseModel):
    id: int
    entity_type: ModerationEntityType
    entity_id: int
    reason: Optional[str]
    status: ModerationStatus
    created_at: datetime
    reviewed_by: Optional[int]
    reviewed_at: Optional[datetime]

    class Config:
        from_attributes = True


class ModerationResolve(BaseModel):
    moderation_id: int
    status: ModerationStatus
    comment: Optional[str] = None

