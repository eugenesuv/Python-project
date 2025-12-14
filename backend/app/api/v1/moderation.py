from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import require_role
from app.models.enums import UserRole, ModerationEntityType, ModerationStatus
from app.models.user import User
from app.schemas.moderation import ModerationQueueResponse, ModerationResolve
from app.services.moderation_service import ModerationService

router = APIRouter()


@router.get("/queue", response_model=List[ModerationQueueResponse])
async def get_moderation_queue(
    limit: int = Query(50, ge=1, le=1000),
    entity_type: Optional[ModerationEntityType] = Query(None),
    status: Optional[ModerationStatus] = Query(None),
    current_user: User = Depends(require_role(UserRole.MODERATOR)),
    db: AsyncSession = Depends(get_db)
):
    """Получить очередь модерации с фильтрами"""
    service = ModerationService(db)
    queue = await service.get_queue(
        limit=limit,
        entity_type=entity_type.value if entity_type else None,
        status=status.value if status else None
    )
    return queue


@router.post("/resolve")
async def resolve_moderation(
    resolve_data: ModerationResolve,
    current_user: User = Depends(require_role(UserRole.MODERATOR)),
    db: AsyncSession = Depends(get_db)
):
    """Разрешить задачу модерации"""
    service = ModerationService(db)
    await service.resolve_moderation(resolve_data.moderation_id, resolve_data.status, current_user.id, resolve_data.comment)
    return {"message": "Moderation resolved"}

