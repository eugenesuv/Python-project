from typing import List, Optional, Dict, Any
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.dependencies import get_current_active_user, get_optional_user
from app.schemas.place import PlaceCreate, PlaceResponse, PlaceSearch, PlaceNearbySearch, PlaceNearbyResponse
from app.schemas.event import EventCreate, EventResponse
from app.schemas.review import ReviewSummary
from app.models.user import User
from app.services.place_service import PlaceService
from app.services.recommendation_service import RecommendationService
from app.services.event_service import EventService
from app.services.review_service import ReviewService

router = APIRouter()


@router.get("/search", response_model=List[PlaceResponse])
async def search_places(
    query: Optional[str] = Query(None),
    city: Optional[str] = Query(None),
    categories: Optional[str] = Query(None),  # Comma-separated
    price_range: Optional[str] = Query(None),
    min_rating: Optional[float] = Query(None),
    limit: int = Query(1000, ge=1, le=10000),  # Увеличен лимит для отображения всех мест
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db)
):
    """Поиск мест с фильтрацией и векторным поиском"""
    try:
        search_params = PlaceSearch(
            query=query,
            city=city,
            categories=categories.split(",") if categories else None,
            price_range=price_range,
            min_rating=min_rating,
            limit=limit,
            offset=offset
        )
        
        service = PlaceService(db)
        places = await service.search_places(search_params)
        return places
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Ошибка поиска: {str(e)}")


@router.get("/nearby", response_model=List[PlaceNearbyResponse])
async def search_nearby_places(
    lat: float = Query(..., ge=-90, le=90, description="Широта центра поиска"),
    lng: float = Query(..., ge=-180, le=180, description="Долгота центра поиска"),
    radius: float = Query(..., gt=0, le=10000, description="Радиус поиска в метрах (0-10000)"),
    limit: int = Query(100, ge=1, le=1000, description="Лимит результатов (1-1000)"),
    offset: int = Query(0, ge=0, description="Смещение для пагинации"),
    db: AsyncSession = Depends(get_db)
):
    """Поиск мест в радиусе от заданной точки с сортировкой по расстоянию"""
    try:
        search_params = PlaceNearbySearch(
            lat=lat,
            lng=lng,
            radius=radius,
            limit=limit,
            offset=offset
        )
        
        service = PlaceService(db)
        places = await service.search_nearby(search_params)
        return places
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Ошибка геопоиска: {str(e)}")


@router.get("/{place_id}", response_model=PlaceResponse)
async def get_place(
    place_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Получить информацию о месте с агрегатами"""
    service = PlaceService(db)
    place = await service.get_place_with_aggregates(place_id)
    if not place:
        raise HTTPException(status_code=404, detail="Place not found")
    return place


@router.post("/", response_model=PlaceResponse, status_code=201)
async def create_place(
    place_data: PlaceCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Создать новое место (требует авторизации)"""
    service = PlaceService(db)
    place = await service.create_place(place_data)
    return place


@router.get("/recommendations/personal", response_model=List[PlaceResponse])
async def get_personal_recommendations(
    limit: int = Query(10, ge=1, le=50),
    current_user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db)
):
    """Персонализированные рекомендации для пользователя"""
    user_id = current_user.id if current_user else None
    rec_service = RecommendationService(db)
    recommendations = await rec_service.get_personalized_recommendations(user_id, limit)
    return recommendations


@router.get("/analytics/events", response_model=List[Dict[str, Any]])
async def get_events_analytics(
    place_id: Optional[int] = Query(None, description="Filter by place ID"),
    event_type: Optional[str] = Query(None, description="Filter by event type: view, click, save, share"),
    start_date: Optional[datetime] = Query(None, description="Start date for filtering"),
    end_date: Optional[datetime] = Query(None, description="End date for filtering"),
    db: AsyncSession = Depends(get_db)
):
    """Получить агрегированную аналитику по событиям
    
    Возвращает статистику:
    - place_id: ID места
    - event_type: Тип события
    - count: Количество событий
    - unique_users: Количество уникальных пользователей
    """
    from app.models.enums import EventType
    
    event_type_enum = None
    if event_type:
        try:
            event_type_enum = EventType(event_type)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid event type: {event_type}")
    
    event_service = EventService(db)
    analytics = await event_service.get_analytics(
        place_id=place_id,
        event_type=event_type_enum,
        start_date=start_date,
        end_date=end_date
    )
    return analytics


@router.post("/{place_id}/events", response_model=EventResponse, status_code=201)
async def record_place_event(
    place_id: int,
    event_data: EventCreate,
    current_user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db)
):
    """Записать событие взаимодействия с местом (view, click, save)"""
    # Проверить, что place_id в event_data совпадает с URL
    if event_data.place_id != place_id:
        raise HTTPException(status_code=400, detail="place_id in body must match URL parameter")
    
    # Проверить существование места
    place_service = PlaceService(db)
    place = await place_service.get_place_with_aggregates(place_id)
    if not place:
        raise HTTPException(status_code=404, detail="Place not found")
    
    # Записать событие
    event_service = EventService(db)
    user_id = current_user.id if current_user else None
    event = await event_service.record_event(event_data, user_id)
    return event


@router.get("/{place_id}/events", response_model=List[EventResponse])
async def get_place_events(
    place_id: int,
    event_type: Optional[str] = Query(None, description="Filter by event type: view, click, save"),
    db: AsyncSession = Depends(get_db)
):
    """Получить события для места"""
    # Проверить существование места
    place_service = PlaceService(db)
    place = await place_service.get_place_with_aggregates(place_id)
    if not place:
        raise HTTPException(status_code=404, detail="Place not found")
    
    from app.models.enums import EventType
    event_type_enum = None
    if event_type:
        try:
            event_type_enum = EventType(event_type)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid event type: {event_type}")
    
    event_service = EventService(db)
    events = await event_service.get_place_events(place_id, event_type_enum)
    return events


@router.get("/{place_id}/reviews/summary", response_model=ReviewSummary)
async def get_place_reviews_summary(
    place_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Получить суммаризацию отзывов для места"""
    # Проверить существование места
    place_service = PlaceService(db)
    place = await place_service.get_place_with_aggregates(place_id)
    if not place:
        raise HTTPException(status_code=404, detail="Place not found")
    
    # Получить суммаризацию
    review_service = ReviewService(db)
    summary = await review_service.get_reviews_summary(place_id)
    return summary

