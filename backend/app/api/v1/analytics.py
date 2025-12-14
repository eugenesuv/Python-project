from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_active_user, get_optional_user
from app.models.user import User
from app.models.enums import EventType
from app.services.analytics_service import AnalyticsService

router = APIRouter()


@router.get("/popular", response_model=List[Dict[str, Any]])
async def get_popular_places(
    event_type: Optional[str] = Query(None, description="Тип события: view, click"),
    limit: int = Query(10, ge=1, le=100, description="Количество мест в результате"),
    start_date: Optional[datetime] = Query(None, description="Начальная дата для фильтрации"),
    end_date: Optional[datetime] = Query(None, description="Конечная дата для фильтрации"),
    db: AsyncSession = Depends(get_db)
):
    """
    Получить популярные места по просмотрам или кликам
    
    - **event_type**: Тип события (view, click). Если не указан, учитываются оба типа
    - **limit**: Количество мест в результате (1-100)
    - **start_date**: Начальная дата для фильтрации
    - **end_date**: Конечная дата для фильтрации
    """
    service = AnalyticsService(db)
    
    # Преобразуем строку в EventType
    event_type_enum = None
    if event_type:
        try:
            event_type_enum = EventType(event_type.lower())
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=f"Неверный тип события. Допустимые значения: view, click"
            )
    
    popular_places = await service.get_popular_places(
        event_type=event_type_enum,
        limit=limit,
        start_date=start_date,
        end_date=end_date
    )
    
    return popular_places


@router.get("/trends", response_model=List[Dict[str, Any]])
async def get_trends(
    place_id: Optional[int] = Query(None, description="ID места (если не указан, возвращаются тренды для всех мест)"),
    days: int = Query(7, ge=1, le=365, description="Количество дней для сравнения"),
    limit: int = Query(10, ge=1, le=100, description="Количество мест в результате"),
    db: AsyncSession = Depends(get_db)
):
    """
    Получить тренды роста популярности мест
    
    Сравнивает последние N дней с предыдущими N днями и показывает места с наибольшим ростом популярности.
    
    - **place_id**: ID места (если не указан, возвращаются тренды для всех мест)
    - **days**: Количество дней для сравнения (1-365)
    - **limit**: Количество мест в результате (1-100)
    """
    service = AnalyticsService(db)
    
    trends = await service.get_trends(
        place_id=place_id,
        days=days,
        limit=limit
    )
    
    return trends


@router.get("/conversion", response_model=Dict[str, Any])
async def get_conversion_metrics(
    place_id: Optional[int] = Query(None, description="ID места (если не указан, возвращаются метрики для всех мест)"),
    start_date: Optional[datetime] = Query(None, description="Начальная дата для фильтрации"),
    end_date: Optional[datetime] = Query(None, description="Конечная дата для фильтрации"),
    db: AsyncSession = Depends(get_db)
):
    """
    Получить метрики конверсии (view -> click -> save)
    
    Показывает воронку конверсии: сколько просмотров перешло в клики, сколько кликов в сохранения.
    
    - **place_id**: ID места (если не указан, возвращаются метрики для всех мест)
    - **start_date**: Начальная дата для фильтрации
    - **end_date**: Конечная дата для фильтрации
    """
    service = AnalyticsService(db)
    
    metrics = await service.get_conversion_metrics(
        place_id=place_id,
        start_date=start_date,
        end_date=end_date
    )
    
    return metrics


@router.get("/user/{user_id}", response_model=Dict[str, Any])
async def get_user_analytics(
    user_id: int,
    start_date: Optional[datetime] = Query(None, description="Начальная дата для фильтрации"),
    end_date: Optional[datetime] = Query(None, description="Конечная дата для фильтрации"),
    current_user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Получить персонализированную аналитику для пользователя
    
    Возвращает статистику взаимодействий пользователя с местами, топ мест и метрики конверсии.
    
    - **user_id**: ID пользователя
    - **start_date**: Начальная дата для фильтрации
    - **end_date**: Конечная дата для фильтрации
    
    Примечание: Пользователь может получить аналитику только для своего аккаунта, если не является администратором.
    """
    # Проверяем права доступа
    if current_user:
        if current_user.id != user_id and current_user.role.value != "admin":
            raise HTTPException(
                status_code=403,
                detail="Недостаточно прав для просмотра аналитики другого пользователя"
            )
    else:
        raise HTTPException(
            status_code=401,
            detail="Требуется авторизация"
        )
    
    service = AnalyticsService(db)
    
    analytics = await service.get_user_analytics(
        user_id=user_id,
        start_date=start_date,
        end_date=end_date
    )
    
    return analytics


@router.get("/user/me", response_model=Dict[str, Any])
async def get_my_analytics(
    start_date: Optional[datetime] = Query(None, description="Начальная дата для фильтрации"),
    end_date: Optional[datetime] = Query(None, description="Конечная дата для фильтрации"),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Получить персонализированную аналитику для текущего пользователя
    
    Удобный эндпоинт для получения собственной аналитики без указания user_id.
    
    - **start_date**: Начальная дата для фильтрации
    - **end_date**: Конечная дата для фильтрации
    """
    service = AnalyticsService(db)
    
    analytics = await service.get_user_analytics(
        user_id=current_user.id,
        start_date=start_date,
        end_date=end_date
    )
    
    return analytics




