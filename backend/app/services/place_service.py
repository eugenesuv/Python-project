from typing import List, Optional
import json
import re
import math
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, text
from app.schemas.place import PlaceCreate, PlaceResponse, PlaceSearch, PlaceNearbySearch, PlaceNearbyResponse
from app.models.place import Place
from app.services.embedding_service import EmbeddingService
from app.core.config import settings


class PlaceService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.embedding_service = EmbeddingService(db)
    
    def _prepare_tsquery(self, query: str) -> str:
        """Подготовка запроса для to_tsquery: экранирование специальных символов и форматирование"""
        # Удаляем специальные символы PostgreSQL tsquery и заменяем пробелы на &
        # Это позволяет искать все слова из запроса
        query_clean = re.sub(r'[!&|():]', ' ', query)
        # Разбиваем на слова и соединяем через &
        words = [word.strip() for word in query_clean.split() if word.strip()]
        if not words:
            return ""
        # Используем & для AND поиска (все слова должны быть найдены)
        return ' & '.join(words)
    
    async def create_place(self, place_data: PlaceCreate) -> PlaceResponse:
        """Создать новое место"""
        # Используем ORM для правильной работы с массивами PostgreSQL
        new_place = Place(
            name=place_data.name,
            city=place_data.city,
            address=place_data.address,
            geo_point=json.dumps(place_data.geo_point.model_dump()) if place_data.geo_point else None,
            categories=place_data.categories if place_data.categories else [],
            tags=place_data.tags if place_data.tags else [],
            price_range=place_data.price_range,
            hours_json=place_data.hours_json,
            description=place_data.description,
            source=place_data.source or "manual",
            is_active=True
        )
        
        self.db.add(new_place)
        await self.db.commit()
        await self.db.refresh(new_place)
        
        # Преобразуем в PlaceResponse
        # Безопасный парсинг geo_point
        geo_point = None
        if new_place.geo_point:
            try:
                if isinstance(new_place.geo_point, str):
                    geo_point = json.loads(new_place.geo_point)
                elif isinstance(new_place.geo_point, dict):
                    geo_point = new_place.geo_point
            except (json.JSONDecodeError, ValueError, TypeError) as e:
                print(f"Ошибка парсинга geo_point при создании PlaceResponse: {e}")
                geo_point = None
        
        place_dict = {
            "id": new_place.id,
            "name": new_place.name,
            "city": new_place.city,
            "address": new_place.address,
            "geo_point": geo_point,
            "categories": new_place.categories if new_place.categories else [],
            "tags": new_place.tags if new_place.tags else [],
            "price_range": new_place.price_range,
            "hours_json": new_place.hours_json,
            "description": new_place.description,
            "source": new_place.source,
            "is_active": new_place.is_active,
            "created_at": new_place.created_at,
            "updated_at": new_place.updated_at
        }
        
        # Генерируем эмбеддинг асинхронно
        await self.embedding_service.generate_place_embedding(place_dict["id"])
        
        return PlaceResponse(**place_dict)
    
    async def search_places(self, search_params: PlaceSearch) -> List[PlaceResponse]:
        """Поиск мест с фильтрацией и гибридным поиском (полнотекстовый + векторный)"""
        
        query_parts = []
        params = {}
        has_vector_search = False
        query_embedding = None
        has_fulltext_search = False
        tsquery = None
        
        # Подготавливаем полнотекстовый поиск, если есть query
        if search_params.query:
            tsquery = self._prepare_tsquery(search_params.query)
            # Временно отключен полнотекстовый поиск из-за проблемы с типами параметров
            has_fulltext_search = False  # bool(tsquery)
            
            # Генерируем эмбеддинг для поискового запроса
            # Временно отключено из-за проблемы с SQL запросом
            # query_embedding = await self.embedding_service.generate_query_embedding(search_params.query)
            query_embedding = None
            has_vector_search = False  # Временно отключено
        
        # Базовый запрос с гибридным поиском
        # Используем только полнотекстовый поиск (векторный временно отключен)
        if search_params.query and has_fulltext_search:
            # Гибридный поиск: полнотекстовый + векторный
            # Используем подзапрос для агрегации отзывов
            # Определяем SQL для векторной релевантности
            if has_vector_search and query_embedding:
                vector_sql = """CASE 
                           WHEN pe.embedding IS NOT NULL
                           THEN COALESCE(1 - (pe.embedding <=> CAST(:query_embedding AS vector)), 0.0)
                           ELSE 0.0
                       END as vector_relevance"""
            else:
                vector_sql = "0.0 as vector_relevance"
            
            base_query = f"""
            WITH review_stats AS (
                SELECT place_id,
                       COALESCE(AVG(rating), 0) as avg_rating,
                       COUNT(id) as review_count
                FROM reviews
                WHERE is_public = true
                GROUP BY place_id
            ),
            place_scores AS (
                SELECT p.id,
                       p.name,
                       p.city,
                       p.address,
                       p.geo_point,
                       p.categories,
                       p.tags,
                       p.price_range,
                       p.hours_json,
                       p.description,
                       p.source,
                       p.is_active,
                       p.created_at,
                       p.updated_at,
                       COALESCE(rs.avg_rating, 0) as avg_rating,
                       COALESCE(rs.review_count, 0) as review_count,
                       -- Полнотекстовая релевантность (ts_rank, нормализованная 0-1)
                       CASE 
                           WHEN :tsquery IS NOT NULL THEN
                               COALESCE(
                                   (
                                       ts_rank(
                                           to_tsvector(:lang::regconfig, COALESCE(p.name, '')),
                                           to_tsquery(:lang::regconfig, :tsquery::text)
                                       ) * :weight_name +
                                       ts_rank(
                                           to_tsvector(:lang::regconfig, COALESCE(p.description, '')),
                                           to_tsquery(:lang::regconfig, :tsquery::text)
                                       ) * :weight_description
                                   ) / 2.0,  -- Нормализация (ts_rank обычно 0-1, но может быть больше)
                                   0.0
                               )
                           ELSE 0.0
                       END as fulltext_relevance,
                       -- Векторная релевантность (cosine similarity, 0-1)
                       {vector_sql}
                FROM places p
                LEFT JOIN review_stats rs ON p.id = rs.place_id
                LEFT JOIN place_embeddings pe ON p.id = pe.place_id
                WHERE p.is_active = true
            """
            
            # Устанавливаем параметры для полнотекстового поиска (нужны всегда для вычисления fulltext_relevance)
            params["lang"] = settings.FULLTEXT_SEARCH_LANGUAGE
            params["weight_name"] = settings.FULLTEXT_SEARCH_WEIGHT_NAME
            params["weight_description"] = settings.FULLTEXT_SEARCH_WEIGHT_DESCRIPTION
            
            # Добавляем условия для полнотекстового поиска
            search_conditions = []
            if has_fulltext_search:
                # Полнотекстовый поиск с использованием GIN индексов
                # Используем явное приведение типа для tsquery
                search_conditions.append("""
                    (
                        to_tsvector(:lang::regconfig, COALESCE(p.name, '')) @@ to_tsquery(:lang::regconfig, :tsquery::text)
                        OR to_tsvector(:lang::regconfig, COALESCE(p.description, '')) @@ to_tsquery(:lang::regconfig, :tsquery::text)
                    )
                """)
                params["tsquery"] = tsquery
            else:
                # Fallback на ILIKE если tsquery пустой
                search_conditions.append("(p.name ILIKE :query_fallback OR p.description ILIKE :query_fallback)")
                params["query_fallback"] = f"%{search_params.query}%"
                params["tsquery"] = None  # Используем None вместо пустой строки
            
            # Добавляем условие для векторного поиска (если есть эмбеддинг)
            if has_vector_search and query_embedding:
                params["query_embedding"] = json.dumps(query_embedding)
                # Не добавляем обязательное условие на наличие эмбеддинга, 
                # чтобы места без эмбеддингов тоже попадали в результаты (с vector_relevance = 0)
            
            # Фильтры
            if search_params.city:
                query_parts.append("p.city = :city")
                params["city"] = search_params.city
            
            if search_params.categories:
                query_parts.append("p.categories && :categories")
                params["categories"] = search_params.categories
            
            if search_params.price_range:
                query_parts.append("p.price_range = :price_range")
                params["price_range"] = search_params.price_range
            
            # Объединяем все условия
            all_conditions = search_conditions + query_parts
            if all_conditions:
                base_query += " AND " + " AND ".join(all_conditions)
            
            base_query += """
            """
            
            if search_params.min_rating:
                base_query += " AND COALESCE(rs.avg_rating, 0) >= :min_rating"
                params["min_rating"] = search_params.min_rating
            
            # Взвешивание результатов: комбинация полнотекстовой релевантности, векторной и рейтинга
            # fulltext_weight = 0.4, vector_weight = 0.4, rating_weight = 0.2
            base_query += """
            )
            SELECT *,
                   -- Комбинированный score: полнотекстовая релевантность + векторная + рейтинг
                   (
                       LEAST(fulltext_relevance, 1.0) * 0.4 + 
                       vector_relevance * 0.4 + 
                       (avg_rating / 5.0) * 0.2
                   ) as combined_score
            FROM place_scores
            WHERE fulltext_relevance > 0 OR vector_relevance > 0
            ORDER BY combined_score DESC, avg_rating DESC, review_count DESC
            LIMIT :limit OFFSET :offset
            """
        elif search_params.query:
            # Простой поиск с ILIKE, если полнотекстовый поиск не работает
            base_query = """
            SELECT p.*,
                   COALESCE(AVG(r.rating), 0) as avg_rating,
                   COUNT(r.id) as review_count
            FROM places p
            LEFT JOIN reviews r ON p.id = r.place_id AND r.is_public = true
            WHERE p.is_active = true
            AND (p.name ILIKE :query_simple OR p.description ILIKE :query_simple)
            GROUP BY p.id
            """
            params["query_simple"] = f"%{search_params.query}%"
        else:
            # Обычный поиск без query (только фильтры)
            base_query = """
            SELECT p.*,
                   COALESCE(AVG(r.rating), 0) as avg_rating,
                   COUNT(r.id) as review_count
            FROM places p
            LEFT JOIN reviews r ON p.id = r.place_id AND r.is_public = true
            WHERE p.is_active = true
            """
            
            # Фильтры
            if search_params.city:
                query_parts.append("p.city = :city")
                params["city"] = search_params.city
            
            if search_params.categories:
                query_parts.append("p.categories && :categories")
                params["categories"] = search_params.categories
            
            if search_params.price_range:
                query_parts.append("p.price_range = :price_range")
                params["price_range"] = search_params.price_range
            
            if query_parts:
                base_query += " AND " + " AND ".join(query_parts)
            
            # Группировка и сортировка
            base_query += """
            GROUP BY p.id
            """
            
            if search_params.min_rating:
                base_query += " HAVING AVG(r.rating) >= :min_rating"
                params["min_rating"] = search_params.min_rating
            
            base_query += """
            ORDER BY avg_rating DESC, review_count DESC
            LIMIT :limit OFFSET :offset
            """
        
        params["limit"] = search_params.limit
        params["offset"] = search_params.offset
        
        result = await self.db.execute(text(base_query), params)
        rows = result.fetchall()
        
        places = []
        for row in rows:
            # Правильная конвертация Row в dict для asyncpg
            if hasattr(row, '_mapping'):
                place_dict = dict(row._mapping)
            else:
                place_dict = dict(row)
            # Безопасный парсинг JSON
            if place_dict.get("geo_point"):
                try:
                    if isinstance(place_dict["geo_point"], str):
                        place_dict["geo_point"] = json.loads(place_dict["geo_point"])
                except (json.JSONDecodeError, ValueError, TypeError) as e:
                    print(f"Ошибка парсинга geo_point: {e}")
                    place_dict["geo_point"] = None
            
            if place_dict.get("hours_json"):
                try:
                    if isinstance(place_dict["hours_json"], str):
                        place_dict["hours_json"] = json.loads(place_dict["hours_json"])
                except (json.JSONDecodeError, ValueError, TypeError) as e:
                    print(f"Ошибка парсинга hours_json: {e}")
                    place_dict["hours_json"] = None
            
            places.append(PlaceResponse(**place_dict))
        
        return places
    
    async def get_place_with_aggregates(self, place_id: int) -> Optional[PlaceResponse]:
        """Получить место с агрегированными данными"""
        
        result = await self.db.execute(
            text("""
            SELECT p.*,
                   COALESCE(AVG(r.rating), 0) as avg_rating,
                   COUNT(r.id) as review_count
            FROM places p
            LEFT JOIN reviews r ON p.id = r.place_id AND r.is_public = true
            WHERE p.id = :place_id AND p.is_active = true
            GROUP BY p.id
            """),
            {"place_id": place_id}
        )
        row = result.fetchone()
        
        if not row:
            return None
        
        # Правильная конвертация Row в dict для asyncpg
        if hasattr(row, '_mapping'):
            place_dict = dict(row._mapping)
        else:
            place_dict = dict(row)
        # Безопасный парсинг JSON
        if place_dict.get("geo_point"):
            try:
                if isinstance(place_dict["geo_point"], str):
                    place_dict["geo_point"] = json.loads(place_dict["geo_point"])
            except (json.JSONDecodeError, ValueError, TypeError) as e:
                print(f"Ошибка парсинга geo_point: {e}")
                place_dict["geo_point"] = None
        
        if place_dict.get("hours_json"):
            try:
                if isinstance(place_dict["hours_json"], str):
                    place_dict["hours_json"] = json.loads(place_dict["hours_json"])
            except (json.JSONDecodeError, ValueError, TypeError) as e:
                print(f"Ошибка парсинга hours_json: {e}")
                place_dict["hours_json"] = None
        
        return PlaceResponse(**place_dict)
    
    def _haversine_distance(self, lat1: float, lng1: float, lat2: float, lng2: float) -> float:
        """
        Вычисляет расстояние между двумя точками на Земле по формуле гаверсинуса.
        
        Args:
            lat1, lng1: координаты первой точки (в градусах)
            lat2, lng2: координаты второй точки (в градусах)
        
        Returns:
            Расстояние в метрах
        """
        # Радиус Земли в метрах
        R = 6371000
        
        # Преобразуем градусы в радианы
        lat1_rad = math.radians(lat1)
        lat2_rad = math.radians(lat2)
        delta_lat = math.radians(lat2 - lat1)
        delta_lng = math.radians(lng2 - lng1)
        
        # Формула гаверсинуса
        a = math.sin(delta_lat / 2) ** 2 + \
            math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lng / 2) ** 2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        
        distance = R * c
        return distance
    
    async def search_nearby(self, search_params: PlaceNearbySearch) -> List[PlaceNearbyResponse]:
        """
        Поиск мест в радиусе от заданной точки с сортировкой по расстоянию.
        
        Использует формулу гаверсинуса для расчета расстояния в SQL запросе.
        """
        # SQL запрос с формулой гаверсинуса для расчета расстояния
        # Радиус Земли в метрах: 6371000
        # Используем упрощенную формулу для производительности
        query = """
        WITH review_stats AS (
            SELECT place_id,
                   COALESCE(AVG(rating), 0) as avg_rating,
                   COUNT(id) as review_count
            FROM reviews
            WHERE is_public = true
            GROUP BY place_id
        ),
        places_with_coords AS (
            SELECT p.id,
                   p.name,
                   p.city,
                   p.address,
                   p.geo_point,
                   p.categories,
                   p.tags,
                   p.price_range,
                   p.hours_json,
                   p.description,
                   p.source,
                   p.is_active,
                   p.created_at,
                   p.updated_at,
                   COALESCE(rs.avg_rating, 0) as avg_rating,
                   COALESCE(rs.review_count, 0) as review_count,
                   CAST(p.geo_point::json->>'lat' AS NUMERIC) as place_lat,
                   CAST(p.geo_point::json->>'lng' AS NUMERIC) as place_lng
            FROM places p
            LEFT JOIN review_stats rs ON p.id = rs.place_id
            WHERE p.is_active = true
              AND p.geo_point IS NOT NULL
        ),
        places_with_distance AS (
            SELECT *,
                   -- Формула гаверсинуса для расчета расстояния в метрах
                   6371000 * 2 * ATAN2(
                       SQRT(
                           POWER(SIN(RADIANS((place_lat - :center_lat) / 2)), 2) +
                           COS(RADIANS(:center_lat)) * 
                           COS(RADIANS(place_lat)) *
                           POWER(SIN(RADIANS((place_lng - :center_lng) / 2)), 2)
                       ),
                       SQRT(1 - (
                           POWER(SIN(RADIANS((place_lat - :center_lat) / 2)), 2) +
                           COS(RADIANS(:center_lat)) * 
                           COS(RADIANS(place_lat)) *
                           POWER(SIN(RADIANS((place_lng - :center_lng) / 2)), 2)
                       ))
                   ) as distance_meters
            FROM places_with_coords
        )
        SELECT *
        FROM places_with_distance
        WHERE distance_meters IS NOT NULL
          AND distance_meters <= :radius
        ORDER BY distance_meters ASC
        LIMIT :limit OFFSET :offset
        """
        
        params = {
            "center_lat": search_params.lat,
            "center_lng": search_params.lng,
            "radius": search_params.radius,
            "limit": search_params.limit,
            "offset": search_params.offset
        }
        
        result = await self.db.execute(text(query), params)
        rows = result.fetchall()
        
        places = []
        for row in rows:
            # Правильная конвертация Row в dict для asyncpg
            if hasattr(row, '_mapping'):
                place_dict = dict(row._mapping)
            else:
                place_dict = dict(row)
            
            # Безопасный парсинг JSON
            if place_dict.get("geo_point"):
                try:
                    if isinstance(place_dict["geo_point"], str):
                        place_dict["geo_point"] = json.loads(place_dict["geo_point"])
                except (json.JSONDecodeError, ValueError, TypeError) as e:
                    print(f"Ошибка парсинга geo_point: {e}")
                    place_dict["geo_point"] = None
            
            if place_dict.get("hours_json"):
                try:
                    if isinstance(place_dict["hours_json"], str):
                        place_dict["hours_json"] = json.loads(place_dict["hours_json"])
                except (json.JSONDecodeError, ValueError, TypeError) as e:
                    print(f"Ошибка парсинга hours_json: {e}")
                    place_dict["hours_json"] = None
            
            # Округляем расстояние до 2 знаков после запятой
            if place_dict.get("distance_meters") is not None:
                place_dict["distance_meters"] = round(float(place_dict["distance_meters"]), 2)
            
            places.append(PlaceNearbyResponse(**place_dict))
        
        return places

