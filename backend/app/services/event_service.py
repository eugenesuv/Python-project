from typing import Optional, List, Dict, Any
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, distinct
from app.models.event import Event
from app.models.enums import EventType
from app.schemas.event import EventCreate, EventResponse


class EventService:
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def record_event(
        self,
        event_data: EventCreate,
        user_id: Optional[int] = None
    ) -> EventResponse:
        """Записать событие взаимодействия пользователя с местом"""
        event = Event(
            user_id=user_id,
            place_id=event_data.place_id,
            type=event_data.type
        )
        self.db.add(event)
        await self.db.commit()
        await self.db.refresh(event)
        return EventResponse.model_validate(event)
    
    async def get_user_events(
        self,
        user_id: int,
        event_type: Optional[EventType] = None,
        limit: Optional[int] = None
    ) -> List[EventResponse]:
        """Получить события пользователя"""
        query = select(Event).where(Event.user_id == user_id)
        
        if event_type:
            query = query.where(Event.type == event_type)
        
        query = query.order_by(Event.ts.desc())
        
        if limit:
            query = query.limit(limit)
        
        result = await self.db.execute(query)
        events = result.scalars().all()
        return [EventResponse.model_validate(event) for event in events]
    
    async def get_place_events(
        self,
        place_id: int,
        event_type: Optional[EventType] = None
    ) -> List[EventResponse]:
        """Получить события для места"""
        query = select(Event).where(Event.place_id == place_id)
        
        if event_type:
            query = query.where(Event.type == event_type)
        
        query = query.order_by(Event.ts.desc())
        
        result = await self.db.execute(query)
        events = result.scalars().all()
        return [EventResponse.model_validate(event) for event in events]
    
    async def get_user_place_interactions(
        self,
        user_id: int
    ) -> dict:
        """Получить все взаимодействия пользователя с местами в виде словаря {place_id: [event_types]}"""
        query = select(Event).where(
            and_(Event.user_id == user_id, Event.type.in_([EventType.VIEW, EventType.CLICK, EventType.SAVE]))
        )
        result = await self.db.execute(query)
        events = result.scalars().all()
        
        interactions = {}
        for event in events:
            if event.place_id not in interactions:
                interactions[event.place_id] = []
            interactions[event.place_id].append(event.type)
        
        return interactions
    
    async def get_all_user_interactions(self) -> dict:
        """Получить все взаимодействия всех пользователей для построения user-item матрицы
        Возвращает: {user_id: {place_id: weight}}
        weight = 1.0 для VIEW, 2.0 для CLICK, 3.0 для SAVE
        """
        query = select(Event).where(
            Event.user_id.isnot(None),
            Event.type.in_([EventType.VIEW, EventType.CLICK, EventType.SAVE])
        )
        result = await self.db.execute(query)
        events = result.scalars().all()
        
        # Веса для разных типов событий
        weights = {
            EventType.VIEW: 1.0,
            EventType.CLICK: 2.0,
            EventType.SAVE: 3.0
        }
        
        user_item_matrix = {}
        for event in events:
            if event.user_id not in user_item_matrix:
                user_item_matrix[event.user_id] = {}
            
            weight = weights.get(event.type, 1.0)
            # Если пользователь уже взаимодействовал с местом, берем максимальный вес
            if event.place_id in user_item_matrix[event.user_id]:
                user_item_matrix[event.user_id][event.place_id] = max(
                    user_item_matrix[event.user_id][event.place_id],
                    weight
                )
            else:
                user_item_matrix[event.user_id][event.place_id] = weight
        
        return user_item_matrix
    
    async def get_analytics(
        self,
        place_id: Optional[int] = None,
        event_type: Optional[EventType] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> List[Dict[str, Any]]:
        """Агрегация событий для аналитики
        
        Возвращает статистику по событиям:
        - place_id: ID места
        - event_type: Тип события
        - count: Количество событий
        - unique_users: Количество уникальных пользователей
        """
        
        # Строим условия фильтрации
        conditions = []
        
        if place_id:
            conditions.append(Event.place_id == place_id)
        
        if event_type:
            conditions.append(Event.type == event_type)
        
        if start_date:
            conditions.append(Event.ts >= start_date)
        
        if end_date:
            conditions.append(Event.ts <= end_date)
        
        query = select(
            Event.place_id,
            Event.type,
            func.count(Event.id).label('count'),
            func.count(distinct(Event.user_id)).label('unique_users')
        )
        
        if conditions:
            query = query.where(and_(*conditions))
        
        query = query.group_by(Event.place_id, Event.type)
        
        result = await self.db.execute(query)
        rows = result.all()
        
        analytics = []
        for row in rows:
            analytics.append({
                'place_id': row.place_id,
                'event_type': row.type.value,
                'count': row.count,
                'unique_users': row.unique_users
            })
        
        return analytics

