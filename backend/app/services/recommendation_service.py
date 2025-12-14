from typing import List, Optional, Dict, Set
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, text
import json
from collections import defaultdict
from app.schemas.place import PlaceResponse
from app.services.llm_service import LLMService
from app.services.event_service import EventService
from app.models.enums import EventType


class RecommendationService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.llm_service = LLMService(db)
        self.event_service = EventService(db)
    
    def _cosine_similarity(self, vec1: Dict[int, float], vec2: Dict[int, float]) -> float:
        """Вычислить cosine similarity между двумя векторами (словарями)"""
        # Найти общие ключи (места)
        common_items = set(vec1.keys()) & set(vec2.keys())
        
        if not common_items:
            return 0.0
        
        # Вычислить скалярное произведение и нормы
        dot_product = sum(vec1[item] * vec2[item] for item in common_items)
        norm1 = sum(v * v for v in vec1.values()) ** 0.5
        norm2 = sum(v * v for v in vec2.values()) ** 0.5
        
        if norm1 == 0 or norm2 == 0:
            return 0.0
        
        return dot_product / (norm1 * norm2)
    
    async def _build_user_item_matrix(self) -> Dict[int, Dict[int, float]]:
        """Построить user-item матрицу из событий"""
        return await self.event_service.get_all_user_interactions()
    
    async def _find_similar_users(
        self,
        user_id: int,
        user_item_matrix: Dict[int, Dict[int, float]],
        top_k: int = 10
    ) -> List[tuple]:
        """Найти похожих пользователей на основе cosine similarity"""
        if user_id not in user_item_matrix:
            return []
        
        user_vector = user_item_matrix[user_id]
        similarities = []
        
        for other_user_id, other_vector in user_item_matrix.items():
            if other_user_id == user_id:
                continue
            
            similarity = self._cosine_similarity(user_vector, other_vector)
            if similarity > 0:
                similarities.append((other_user_id, similarity))
        
        # Сортировка по убыванию похожести
        similarities.sort(key=lambda x: x[1], reverse=True)
        return similarities[:top_k]
    
    async def _get_collaborative_recommendations(
        self,
        user_id: int,
        user_item_matrix: Dict[int, Dict[int, float]],
        limit: int = 10
    ) -> Dict[int, float]:
        """Получить рекомендации на основе collaborative filtering"""
        # Найти похожих пользователей
        similar_users = await self._find_similar_users(user_id, user_item_matrix)
        
        if not similar_users:
            return {}
        
        # Получить места, с которыми пользователь уже взаимодействовал
        user_interactions = user_item_matrix.get(user_id, {})
        user_places = set(user_interactions.keys())
        
        # Собрать рекомендации от похожих пользователей
        recommendations = defaultdict(float)
        
        for similar_user_id, similarity in similar_users:
            similar_user_interactions = user_item_matrix.get(similar_user_id, {})
            
            for place_id, weight in similar_user_interactions.items():
                # Пропускаем места, с которыми пользователь уже взаимодействовал
                if place_id in user_places:
                    continue
                
                # Взвешенная сумма: similarity * weight
                recommendations[place_id] += similarity * weight
        
        return dict(recommendations)
    
    async def _get_popular_places(
        self,
        exclude_place_ids: Set[int],
        limit: int = 10
    ) -> List[int]:
        """Получить популярные места на основе количества событий и рейтингов"""
        result = await self.db.execute(
            text("""
            SELECT p.id,
                   COALESCE(AVG(r.rating), 0) as avg_rating,
                   COUNT(DISTINCT r.id) as review_count,
                   COUNT(DISTINCT e.id) as event_count
            FROM places p
            LEFT JOIN reviews r ON p.id = r.place_id AND r.is_public = true
            LEFT JOIN events e ON p.id = e.place_id
            WHERE p.is_active = true
            GROUP BY p.id
            HAVING COUNT(DISTINCT e.id) > 0 OR COUNT(DISTINCT r.id) > 0
            ORDER BY event_count DESC, review_count DESC, avg_rating DESC
            LIMIT :limit
            """),
            {"limit": limit * 2}  # Берем больше, чтобы после фильтрации хватило
        )
        
        rows = result.fetchall()
        popular_places = []
        
        for row in rows:
            place_id = row[0]
            if place_id not in exclude_place_ids:
                popular_places.append(place_id)
                if len(popular_places) >= limit:
                    break
        
        return popular_places
    
    async def _get_content_based_recommendations(
        self,
        user_id: int,
        limit: int = 10
    ) -> Dict[int, float]:
        """Получить рекомендации на основе контента (категории, теги)"""
        # Получить взаимодействия пользователя
        user_interactions = await self.event_service.get_user_place_interactions(user_id)
        
        if not user_interactions:
            return {}
        
        # Получить категории и теги мест, с которыми пользователь взаимодействовал
        place_ids = list(user_interactions.keys())
        
        if not place_ids:
            return {}
        
        result = await self.db.execute(
            text("""
            SELECT id, categories, tags
            FROM places
            WHERE id = ANY(:place_ids) AND is_active = true
            """),
            {"place_ids": place_ids}
        )
        
        rows = result.fetchall()
        user_categories = set()
        user_tags = set()
        
        for row in rows:
            if row[1]:  # categories
                user_categories.update(row[1])
            if row[2]:  # tags
                user_tags.update(row[2])
        
        if not user_categories and not user_tags:
            return {}
        
        # Найти места с похожими категориями/тегами
        result = await self.db.execute(
            text("""
            SELECT p.id,
                   CASE 
                       WHEN p.categories && :user_categories THEN 1.0 ELSE 0.0 END +
                   CASE 
                       WHEN p.tags && :user_tags THEN 0.5 ELSE 0.0 END as similarity
            FROM places p
            LEFT JOIN events e ON p.id = e.place_id AND e.user_id = :user_id
            WHERE p.is_active = true 
              AND e.id IS NULL
              AND (p.categories && :user_categories OR p.tags && :user_tags)
            ORDER BY similarity DESC
            LIMIT :limit
            """),
            {
                "user_categories": list(user_categories),
                "user_tags": list(user_tags),
                "user_id": user_id,
                "limit": limit
            }
        )
        
        rows = result.fetchall()
        recommendations = {}
        
        for row in rows:
            place_id = row[0]
            similarity = float(row[1])
            if similarity > 0:
                recommendations[place_id] = similarity
        
        return recommendations
    
    async def _hybrid_recommendations(
        self,
        user_id: int,
        collaborative_scores: Dict[int, float],
        content_based_scores: Dict[int, float],
        popular_place_ids: List[int],
        limit: int = 10
    ) -> List[int]:
        """Объединить рекомендации из разных источников"""
        # Веса для разных источников
        collaborative_weight = 0.5
        content_weight = 0.3
        popularity_weight = 0.2
        
        # Нормализация collaborative scores
        if collaborative_scores:
            max_collab = max(collaborative_scores.values())
            if max_collab > 0:
                collaborative_scores = {
                    k: v / max_collab for k, v in collaborative_scores.items()
                }
        
        # Нормализация content-based scores
        if content_based_scores:
            max_content = max(content_based_scores.values())
            if max_content > 0:
                content_based_scores = {
                    k: v / max_content for k, v in content_based_scores.items()
                }
        
        # Объединить все рекомендации
        final_scores = defaultdict(float)
        
        # Collaborative filtering
        for place_id, score in collaborative_scores.items():
            final_scores[place_id] += collaborative_weight * score
        
        # Content-based
        for place_id, score in content_based_scores.items():
            final_scores[place_id] += content_weight * score
        
        # Popularity (равномерное распределение весов)
        if popular_place_ids:
            popularity_score = 1.0 / len(popular_place_ids)
            for place_id in popular_place_ids:
                final_scores[place_id] += popularity_weight * popularity_score
        
        # Сортировка по убыванию итогового скора
        sorted_places = sorted(
            final_scores.items(),
            key=lambda x: x[1],
            reverse=True
        )
        
        return [place_id for place_id, _ in sorted_places[:limit]]
    
    async def _places_to_responses(self, place_ids: List[int]) -> List[PlaceResponse]:
        """Преобразовать список ID мест в PlaceResponse"""
        if not place_ids:
            return []
        
        # Создаем словарь для сохранения порядка
        place_order = {place_id: idx for idx, place_id in enumerate(place_ids)}
        
        result = await self.db.execute(
            text("""
            SELECT p.*,
                   COALESCE(AVG(r.rating), 0) as avg_rating,
                   COUNT(r.id) as review_count
            FROM places p
            LEFT JOIN reviews r ON p.id = r.place_id AND r.is_public = true
            WHERE p.id = ANY(:place_ids) AND p.is_active = true
            GROUP BY p.id
            """),
            {"place_ids": place_ids}
        )
        
        rows = result.fetchall()
        places_dict = {}
        
        for row in rows:
            if hasattr(row, '_mapping'):
                place_dict = dict(row._mapping)
            else:
                place_dict = dict(row)
            
            place_id = place_dict["id"]
            
            if place_dict.get("geo_point") and isinstance(place_dict["geo_point"], str):
                try:
                    place_dict["geo_point"] = json.loads(place_dict["geo_point"])
                except (json.JSONDecodeError, ValueError):
                    place_dict["geo_point"] = None
            
            if place_dict.get("hours_json") and isinstance(place_dict["hours_json"], str):
                try:
                    place_dict["hours_json"] = json.loads(place_dict["hours_json"])
                except (json.JSONDecodeError, ValueError):
                    place_dict["hours_json"] = None
            
            places_dict[place_id] = PlaceResponse(**place_dict)
        
        # Сортируем по исходному порядку
        places = [places_dict[place_id] for place_id in place_ids if place_id in places_dict]
        
        return places
    
    async def get_personalized_recommendations(
        self,
        user_id: Optional[int],
        limit: int = 10
    ) -> List[PlaceResponse]:
        """Персонализированные рекомендации с гибридным подходом"""
        
        if not user_id:
            # Холодный старт: популярные места
            result = await self.db.execute(
                text("""
                SELECT p.*,
                       COALESCE(AVG(r.rating), 0) as avg_rating,
                       COUNT(r.id) as review_count
                FROM places p
                LEFT JOIN reviews r ON p.id = r.place_id AND r.is_public = true
                LEFT JOIN events e ON p.id = e.place_id
                WHERE p.is_active = true
                GROUP BY p.id
                ORDER BY COUNT(e.id) DESC, review_count DESC, avg_rating DESC
                LIMIT :limit
                """),
                {"limit": limit}
            )
            
            rows = result.fetchall()
            places = []
            
            for row in rows:
                if hasattr(row, '_mapping'):
                    place_dict = dict(row._mapping)
                else:
                    place_dict = dict(row)
                
                if place_dict.get("geo_point") and isinstance(place_dict["geo_point"], str):
                    try:
                        place_dict["geo_point"] = json.loads(place_dict["geo_point"])
                    except (json.JSONDecodeError, ValueError):
                        place_dict["geo_point"] = None
                
                if place_dict.get("hours_json") and isinstance(place_dict["hours_json"], str):
                    try:
                        place_dict["hours_json"] = json.loads(place_dict["hours_json"])
                    except (json.JSONDecodeError, ValueError):
                        place_dict["hours_json"] = None
                
                places.append(PlaceResponse(**place_dict))
            
            return places
        
        # Для авторизованных пользователей: гибридный подход
        try:
            # 1. Построить user-item матрицу
            user_item_matrix = await self._build_user_item_matrix()
            
            # Проверить, есть ли у пользователя история взаимодействий
            user_has_history = user_id in user_item_matrix and len(user_item_matrix[user_id]) > 0
            
            if not user_has_history:
                # Fallback: популярные места для новых пользователей
                user_interactions = await self.event_service.get_user_place_interactions(user_id)
                exclude_places = set(user_interactions.keys())
                popular_place_ids = await self._get_popular_places(exclude_places, limit)
                return await self._places_to_responses(popular_place_ids)
            
            # 2. Collaborative filtering
            collaborative_scores = await self._get_collaborative_recommendations(
                user_id, user_item_matrix, limit
            )
            
            # 3. Content-based filtering
            content_based_scores = await self._get_content_based_recommendations(user_id, limit)
            
            # 4. Популярные места
            user_interactions = await self.event_service.get_user_place_interactions(user_id)
            exclude_places = set(user_interactions.keys())
            # Добавить места из collaborative и content-based
            exclude_places.update(collaborative_scores.keys())
            exclude_places.update(content_based_scores.keys())
            
            popular_place_ids = await self._get_popular_places(exclude_places, limit // 2)
            
            # 5. Гибридное объединение
            recommended_place_ids = await self._hybrid_recommendations(
                user_id,
                collaborative_scores,
                content_based_scores,
                popular_place_ids,
                limit
            )
            
            # Если рекомендаций недостаточно, добавить популярные
            if len(recommended_place_ids) < limit:
                additional_needed = limit - len(recommended_place_ids)
                exclude_places.update(recommended_place_ids)
                additional_popular = await self._get_popular_places(exclude_places, additional_needed)
                recommended_place_ids.extend(additional_popular)
            
            return await self._places_to_responses(recommended_place_ids[:limit])
            
        except Exception as e:
            # В случае ошибки возвращаем популярные места
            import traceback
            traceback.print_exc()
            
            result = await self.db.execute(
                text("""
                SELECT p.*,
                       COALESCE(AVG(r.rating), 0) as avg_rating,
                       COUNT(r.id) as review_count
                FROM places p
                LEFT JOIN reviews r ON p.id = r.place_id AND r.is_public = true
                WHERE p.is_active = true
                GROUP BY p.id
                ORDER BY review_count DESC, avg_rating DESC
                LIMIT :limit
                """),
                {"limit": limit}
            )
            
            rows = result.fetchall()
            places = []
            
            for row in rows:
                if hasattr(row, '_mapping'):
                    place_dict = dict(row._mapping)
                else:
                    place_dict = dict(row)
                
                if place_dict.get("geo_point") and isinstance(place_dict["geo_point"], str):
                    try:
                        place_dict["geo_point"] = json.loads(place_dict["geo_point"])
                    except (json.JSONDecodeError, ValueError):
                        place_dict["geo_point"] = None
                
                if place_dict.get("hours_json") and isinstance(place_dict["hours_json"], str):
                    try:
                        place_dict["hours_json"] = json.loads(place_dict["hours_json"])
                    except (json.JSONDecodeError, ValueError):
                        place_dict["hours_json"] = None
                
                places.append(PlaceResponse(**place_dict))
            
            return places
    
    def calculate_bayesian_rating(self, avg_rating: float, review_count: int, C: float = 3.0, m: float = 3.5) -> float:
        """Bayesian average для рейтинга"""
        if review_count == 0:
            return 0.0
        return (C * m + review_count * avg_rating) / (C + review_count)
