from fastapi import APIRouter, Depends, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text, func, select
from typing import List, Optional
from pydantic import BaseModel

from app.core.database import get_db
from app.core.dependencies import require_role
from app.models.enums import UserRole
from app.models.user import User
from app.services.parsing_service import ParsingService
from tasks.parsing_tasks import parse_web_sources, parse_telegram_channels

router = APIRouter()


class ParseRequest(BaseModel):
    sources: Optional[List[str]] = None
    queries: Optional[List[str]] = None
    limit: int = 50


@router.get("/stats")
async def get_stats(
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db)
):
    """Получить статистику системы"""
    # Подсчет мест
    places_result = await db.execute(text("SELECT COUNT(*) FROM places WHERE is_active = true"))
    total_places = places_result.scalar()
    
    # Подсчет отзывов
    reviews_result = await db.execute(text("SELECT COUNT(*) FROM reviews WHERE is_public = true"))
    total_reviews = reviews_result.scalar()
    
    # Подсчет пользователей
    users_result = await db.execute(select(func.count(User.id)).where(User.is_active == True))
    total_users = users_result.scalar()
    
    return {
        "total_places": total_places,
        "total_reviews": total_reviews,
        "total_users": total_users,
        "cache_hit_rate": 0.0,  # TODO: Реализовать отслеживание кэша
        "avg_response_time": 0.0  # TODO: Реализовать метрики
    }


@router.post("/parse/trigger")
async def trigger_parsing(
    request: ParseRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db)
):
    """Запустить парсинг вручную (только для админов)"""
    # Запускаем парсинг в фоне через Celery
    task = parse_web_sources.delay()
    
    return {
        "message": "Парсинг запущен",
        "task_id": task.id,
        "status": "processing"
    }


@router.post("/parse/run-now")
async def run_parsing_now(
    request: ParseRequest,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db)
):
    """Запустить парсинг синхронно (для тестирования)"""
    service = ParsingService(db)
    
    sources = request.sources or ["yandex_maps", "kudago"]
    queries = request.queries or ["рестораны", "бары", "клубы", "кафе"]
    limit = request.limit or 50
    
    results = await service.parse_and_save(sources=sources, queries=queries, limit_per_query=limit)
    total = sum(results.values())
    
    return {
        "message": "Парсинг завершен",
        "results": results,
        "total_saved": total
    }

