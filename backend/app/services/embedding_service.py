from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text
import json
from app.services.llm_service import LLMService
from app.models.place import Place, PlaceEmbedding
from app.models.review import Review, ReviewEmbedding


class EmbeddingService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.llm_service = LLMService(db)
    
    async def generate_place_embedding(self, place_id: int):
        """Генерация эмбеддинга для места"""
        # Получаем данные места
        result = await self.db.execute(
            text("SELECT name, description, categories, tags FROM places WHERE id = :place_id"),
            {"place_id": place_id}
        )
        place = result.fetchone()
        
        if not place:
            return
        
        # Формируем текст для эмбеддинга
        text_parts = [
            place.name or "",
            place.description or "",
            " ".join(place.categories or []),
            " ".join(place.tags or [])
        ]
        text_for_embedding = " ".join(text_parts).strip()
        
        if not text_for_embedding:
            return
        
        # Генерируем эмбеддинг
        embedding = await self.llm_service.generate_embedding(text_for_embedding)
        
        if embedding:
            # Сохраняем в БД
            await self.db.execute(
                text("""
                INSERT INTO place_embeddings (place_id, embedding)
                VALUES (:place_id, :embedding::vector)
                ON CONFLICT (place_id) DO UPDATE
                SET embedding = :embedding::vector, updated_at = NOW()
                """),
                {
                    "place_id": place_id,
                    "embedding": json.dumps(embedding)
                }
            )
            await self.db.commit()
    
    async def generate_review_embedding(self, review_id: int):
        """Генерация эмбеддинга для отзыва"""
        result = await self.db.execute(
            text("SELECT text FROM reviews WHERE id = :review_id"),
            {"review_id": review_id}
        )
        review = result.fetchone()
        
        if not review or not review.text:
            return
        
        # Генерируем эмбеддинг
        embedding = await self.llm_service.generate_embedding(review.text)
        
        if embedding:
            await self.db.execute(
                text("""
                INSERT INTO review_embeddings (review_id, embedding)
                VALUES (:review_id, :embedding::vector)
                ON CONFLICT (review_id) DO UPDATE
                SET embedding = :embedding::vector
                """),
                {
                    "review_id": review_id,
                    "embedding": json.dumps(embedding)
                }
            )
            await self.db.commit()
    
    async def generate_query_embedding(self, query: str) -> Optional[list]:
        """Генерация эмбеддинга для поискового запроса"""
        if not query or not query.strip():
            return None
        
        # Генерируем эмбеддинг для запроса
        embedding = await self.llm_service.generate_embedding(query.strip())
        return embedding

