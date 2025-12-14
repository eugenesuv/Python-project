from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, distinct, case, desc, asc
from sqlalchemy.orm import selectinload
from app.models.event import Event
from app.models.place import Place
from app.models.enums import EventType


class AnalyticsService:
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def get_popular_places(
        self,
        event_type: Optional[EventType] = None,
        limit: int = 10,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> List[Dict[str, Any]]:
        """
        Получить популярные места по просмотрам или кликам
        
        Args:
            event_type: Тип события (VIEW, CLICK). Если None, учитываются оба типа
            limit: Количество мест в результате
            start_date: Начальная дата для фильтрации
            end_date: Конечная дата для фильтрации
        
        Returns:
            Список словарей с информацией о местах и их статистике
        """
        # Строим условия фильтрации
        conditions = []
        
        if event_type:
            conditions.append(Event.type == event_type)
        else:
            # Если тип не указан, учитываем VIEW и CLICK
            conditions.append(Event.type.in_([EventType.VIEW, EventType.CLICK]))
        
        if start_date:
            conditions.append(Event.ts >= start_date)
        
        if end_date:
            conditions.append(Event.ts <= end_date)
        
        # Агрегируем события по местам
        query = select(
            Event.place_id,
            func.count(Event.id).label('total_events'),
            func.count(distinct(Event.user_id)).label('unique_users'),
            func.sum(case((Event.type == EventType.VIEW, 1), else_=0)).label('views'),
            func.sum(case((Event.type == EventType.CLICK, 1), else_=0)).label('clicks')
        )
        
        if conditions:
            query = query.where(and_(*conditions))
        
        query = query.group_by(Event.place_id).order_by(desc('total_events')).limit(limit)
        
        result = await self.db.execute(query)
        rows = result.all()
        
        # Получаем информацию о местах
        place_ids = [row.place_id for row in rows]
        if not place_ids:
            return []
        
        places_query = select(Place).where(Place.id.in_(place_ids))
        places_result = await self.db.execute(places_query)
        places = {place.id: place for place in places_result.scalars().all()}
        
        # Формируем результат
        popular_places = []
        for row in rows:
            place = places.get(row.place_id)
            if place:
                popular_places.append({
                    'place_id': row.place_id,
                    'place_name': place.name,
                    'city': place.city,
                    'total_events': row.total_events,
                    'views': row.views or 0,
                    'clicks': row.clicks or 0,
                    'unique_users': row.unique_users
                })
        
        return popular_places
    
    async def get_trends(
        self,
        place_id: Optional[int] = None,
        days: int = 7,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Получить тренды роста популярности мест
        
        Args:
            place_id: ID места (если None, возвращаются тренды для всех мест)
            days: Количество дней для сравнения (сравниваются последние N дней с предыдущими N днями)
            limit: Количество мест в результате
        
        Returns:
            Список словарей с информацией о трендах
        """
        now = datetime.utcnow()
        current_period_start = now - timedelta(days=days)
        previous_period_start = current_period_start - timedelta(days=days)
        previous_period_end = current_period_start
        
        # Получаем статистику за текущий период
        current_conditions = [
            Event.ts >= current_period_start,
            Event.type.in_([EventType.VIEW, EventType.CLICK])
        ]
        if place_id:
            current_conditions.append(Event.place_id == place_id)
        
        current_query = select(
            Event.place_id,
            func.count(Event.id).label('current_count')
        ).where(and_(*current_conditions)).group_by(Event.place_id)
        
        current_result = await self.db.execute(current_query)
        current_stats = {row.place_id: row.current_count for row in current_result.all()}
        
        # Получаем статистику за предыдущий период
        previous_conditions = [
            Event.ts >= previous_period_start,
            Event.ts < previous_period_end,
            Event.type.in_([EventType.VIEW, EventType.CLICK])
        ]
        if place_id:
            previous_conditions.append(Event.place_id == place_id)
        
        previous_query = select(
            Event.place_id,
            func.count(Event.id).label('previous_count')
        ).where(and_(*previous_conditions)).group_by(Event.place_id)
        
        previous_result = await self.db.execute(previous_query)
        previous_stats = {row.place_id: row.previous_count for row in previous_result.all()}
        
        # Вычисляем рост популярности
        all_place_ids = set(current_stats.keys()) | set(previous_stats.keys())
        
        trends = []
        for pid in all_place_ids:
            current = current_stats.get(pid, 0)
            previous = previous_stats.get(pid, 0)
            
            if previous == 0:
                growth_rate = float('inf') if current > 0 else 0.0
            else:
                growth_rate = ((current - previous) / previous) * 100
            
            trends.append({
                'place_id': pid,
                'current_period_count': current,
                'previous_period_count': previous,
                'growth_rate': growth_rate,
                'growth_absolute': current - previous
            })
        
        # Сортируем по росту популярности
        # Обрабатываем float('inf') при сортировке - бесконечный рост идет первым
        trends.sort(key=lambda x: (
            float('inf') if x['growth_rate'] == float('inf') else x['growth_rate'],
            x['current_period_count']
        ), reverse=True)
        
        # Ограничиваем результат
        if limit:
            trends = trends[:limit]
        
        # Получаем информацию о местах
        place_ids = [t['place_id'] for t in trends]
        if place_ids:
            places_query = select(Place).where(Place.id.in_(place_ids))
            places_result = await self.db.execute(places_query)
            places = {place.id: place for place in places_result.scalars().all()}
            
            for trend in trends:
                place = places.get(trend['place_id'])
                if place:
                    trend['place_name'] = place.name
                    trend['city'] = place.city
                else:
                    trend['place_name'] = None
                    trend['city'] = None
        
        return trends
    
    async def get_conversion_metrics(
        self,
        place_id: Optional[int] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Получить метрики конверсии (view -> click -> save)
        
        Args:
            place_id: ID места (если None, возвращаются метрики для всех мест)
            start_date: Начальная дата для фильтрации
            end_date: Конечная дата для фильтрации
        
        Returns:
            Словарь с метриками конверсии
        """
        # Строим условия фильтрации
        conditions = []
        
        if place_id:
            conditions.append(Event.place_id == place_id)
        
        if start_date:
            conditions.append(Event.ts >= start_date)
        
        if end_date:
            conditions.append(Event.ts <= end_date)
        
        # Подсчитываем события по типам
        query = select(
            func.sum(case((Event.type == EventType.VIEW, 1), else_=0)).label('views'),
            func.sum(case((Event.type == EventType.CLICK, 1), else_=0)).label('clicks'),
            func.sum(case((Event.type == EventType.SAVE, 1), else_=0)).label('saves'),
            func.count(distinct(Event.place_id)).label('places_count')
        )
        
        if conditions:
            query = query.where(and_(*conditions))
        
        result = await self.db.execute(query)
        row = result.first()
        
        views = row.views or 0
        clicks = row.clicks or 0
        saves = row.saves or 0
        
        # Вычисляем конверсии
        view_to_click = (clicks / views * 100) if views > 0 else 0.0
        click_to_save = (saves / clicks * 100) if clicks > 0 else 0.0
        view_to_save = (saves / views * 100) if views > 0 else 0.0
        
        return {
            'views': views,
            'clicks': clicks,
            'saves': saves,
            'view_to_click_rate': round(view_to_click, 2),
            'click_to_save_rate': round(click_to_save, 2),
            'view_to_save_rate': round(view_to_save, 2),
            'places_count': row.places_count or 0
        }
    
    async def get_user_analytics(
        self,
        user_id: int,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Получить персонализированную аналитику для пользователя
        
        Args:
            user_id: ID пользователя
            start_date: Начальная дата для фильтрации
            end_date: Конечная дата для фильтрации
        
        Returns:
            Словарь с персонализированной аналитикой
        """
        # Строим условия фильтрации
        conditions = [Event.user_id == user_id]
        
        if start_date:
            conditions.append(Event.ts >= start_date)
        
        if end_date:
            conditions.append(Event.ts <= end_date)
        
        # Подсчитываем события по типам
        query = select(
            func.sum(case((Event.type == EventType.VIEW, 1), else_=0)).label('views'),
            func.sum(case((Event.type == EventType.CLICK, 1), else_=0)).label('clicks'),
            func.sum(case((Event.type == EventType.SAVE, 1), else_=0)).label('saves'),
            func.sum(case((Event.type == EventType.SHARE, 1), else_=0)).label('shares'),
            func.count(distinct(Event.place_id)).label('places_interacted'),
            func.count(Event.id).label('total_events')
        ).where(and_(*conditions))
        
        result = await self.db.execute(query)
        row = result.first()
        
        views = row.views or 0
        clicks = row.clicks or 0
        saves = row.saves or 0
        shares = row.shares or 0
        total_events = row.total_events or 0
        
        # Получаем топ мест пользователя
        top_places_query = select(
            Event.place_id,
            func.count(Event.id).label('event_count')
        ).where(and_(*conditions)).group_by(Event.place_id).order_by(desc('event_count')).limit(5)
        
        top_places_result = await self.db.execute(top_places_query)
        top_place_ids = [row.place_id for row in top_places_result.all()]
        
        # Получаем информацию о местах
        places_info = []
        if top_place_ids:
            places_query = select(Place).where(Place.id.in_(top_place_ids))
            places_result = await self.db.execute(places_query)
            places = {place.id: place for place in places_result.scalars().all()}
            
            for row in top_places_result.all():
                place = places.get(row.place_id)
                if place:
                    places_info.append({
                        'place_id': row.place_id,
                        'place_name': place.name,
                        'city': place.city,
                        'event_count': row.event_count
                    })
        
        # Вычисляем конверсии для пользователя
        view_to_click = (clicks / views * 100) if views > 0 else 0.0
        click_to_save = (saves / clicks * 100) if clicks > 0 else 0.0
        
        return {
            'user_id': user_id,
            'total_events': total_events,
            'views': views,
            'clicks': clicks,
            'saves': saves,
            'shares': shares,
            'places_interacted': row.places_interacted or 0,
            'view_to_click_rate': round(view_to_click, 2),
            'click_to_save_rate': round(click_to_save, 2),
            'top_places': places_info
        }

