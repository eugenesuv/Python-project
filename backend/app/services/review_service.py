from typing import List, Optional, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, text
import json
import logging
import hashlib
import redis
import os
import uuid
from pathlib import Path
from app.schemas.review import ReviewCreate, ReviewResponse, ReviewSummary
from app.models.review import Review
from app.models.moderation import ModerationQueue
from app.models.enums import ModerationStatus, ModerationEntityType
from app.services.embedding_service import EmbeddingService
from app.services.moderation_service import ModerationService
from app.services.llm_service import LLMService
from app.core.sanitization import sanitize_html, sanitize_url
from app.core.config import settings
from app.core.file_validation import validate_image_file, sanitize_filename, FileValidationError

logger = logging.getLogger(__name__)
redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)


class ReviewService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.embedding_service = EmbeddingService(db)
        self.moderation_service = ModerationService(db)
    
    async def create_review(self, review_data: ReviewCreate, user_id: int) -> ReviewResponse:
        """Создать отзыв с санитизацией данных"""
        # Санитизация HTML в тексте отзыва для защиты от XSS
        sanitized_text = sanitize_html(review_data.text) if review_data.text else None
        
        # Санитизация URL фотографий
        sanitized_photos = []
        for photo_url in review_data.photos:
            sanitized_url = sanitize_url(photo_url)
            if sanitized_url:
                sanitized_photos.append(sanitized_url)
        
        result = await self.db.execute(
            text("""
            INSERT INTO reviews (place_id, user_id, rating, text, photos, is_public)
            VALUES (:place_id, :user_id, :rating, :text, :photos, true)
            RETURNING id, place_id, user_id, rating, text, photos, is_public, created_at
            """),
            {
                "place_id": review_data.place_id,
                "user_id": user_id,
                "rating": review_data.rating,
                "text": sanitized_text,
                "photos": sanitized_photos
            }
        )
        review_row = result.fetchone()
        await self.db.commit()
        
        # Правильная конвертация Row в dict для asyncpg
        if hasattr(review_row, '_mapping'):
            review_dict = dict(review_row._mapping)
        else:
            review_dict = dict(review_row)
        
        # Генерируем эмбеддинг асинхронно
        if review_dict.get("text"):
            await self.embedding_service.generate_review_embedding(review_dict["id"])
        
        # Инвалидируем кэш суммаризации для этого места
        await self._invalidate_summary_cache(review_data.place_id)
        
        return ReviewResponse(**review_dict)
    
    async def get_review(self, review_id: int) -> Optional[ReviewResponse]:
        """Получить отзыв по ID (для модерации, включая скрытые)"""
        result = await self.db.execute(
            text("""
            SELECT id, place_id, user_id, rating, text, photos, is_public, created_at
            FROM reviews
            WHERE id = :review_id
            """),
            {"review_id": review_id}
        )
        row = result.fetchone()
        if not row:
            return None
        
        if hasattr(row, '_mapping'):
            review_dict = dict(row._mapping)
        else:
            review_dict = dict(row)
        return ReviewResponse(**review_dict)
    
    async def get_place_reviews(self, place_id: int, limit: int = 20, offset: int = 0) -> List[ReviewResponse]:
        """Получить отзывы для места"""
        result = await self.db.execute(
            text("""
            SELECT id, place_id, user_id, rating, text, photos, is_public, created_at
            FROM reviews
            WHERE place_id = :place_id AND is_public = true
            ORDER BY created_at DESC
            LIMIT :limit OFFSET :offset
            """),
            {"place_id": place_id, "limit": limit, "offset": offset}
        )
        rows = result.fetchall()
        reviews = []
        for row in rows:
            if hasattr(row, '_mapping'):
                review_dict = dict(row._mapping)
            else:
                review_dict = dict(row)
            reviews.append(ReviewResponse(**review_dict))
        return reviews
    
    async def moderate_review(self, review_id: int, confidence_threshold: float = 0.7):
        """
        Автоматическая модерация отзыва с использованием ML модели
        
        Args:
            review_id: ID отзыва для модерации
            confidence_threshold: Порог уверенности для автоматического отклонения
        """
        result = await self.db.execute(
            text("SELECT text FROM reviews WHERE id = :review_id"),
            {"review_id": review_id}
        )
        review = result.fetchone()
        
        if not review:
            logger.warning(f"Review {review_id} not found for moderation")
            return
        
        # Правильная конвертация Row в dict
        if hasattr(review, '_mapping'):
            review_dict = dict(review._mapping)
        else:
            review_dict = dict(review)
        
        review_text = review_dict.get("text")
        if not review_text:
            logger.warning(f"Review {review_id} has no text for moderation")
            return
        
        # Используем ML модель для классификации
        try:
            classification = await self.moderation_service.classify_content(
                review_text, 
                confidence_threshold
            )
            
            # Логирование для улучшения модели
            logger.info(
                f"Review {review_id} moderation: "
                f"toxic={classification['is_toxic']} "
                f"(score={classification['toxicity_score']:.2f}), "
                f"spam={classification['is_spam']} "
                f"(score={classification['spam_score']:.2f}), "
                f"ad={classification['is_advertisement']} "
                f"(score={classification['advertisement_score']:.2f}), "
                f"confidence={classification['confidence']:.2f}"
            )
            
            # Автоматическое отклонение с высокой уверенностью
            if classification['should_reject']:
                # Добавляем в очередь модерации
                try:
                    await self.db.execute(
                        text("""
                        INSERT INTO moderation_queue (entity_type, entity_id, reason, status)
                        VALUES (:entity_type, :entity_id, :reason, :status)
                        """),
                        {
                            "entity_type": ModerationEntityType.REVIEW.value,
                            "entity_id": review_id,
                            "reason": classification['reason'],
                            "status": ModerationStatus.PENDING.value
                        }
                    )
                    await self.db.commit()
                except Exception as insert_error:
                    logger.error(f"Error inserting into moderation_queue: {insert_error}")
                    await self.db.rollback()
                    raise
                
                # Если уверенность очень высокая (>0.9), автоматически скрываем
                if classification['confidence'] > 0.9:
                    await self.db.execute(
                        text("UPDATE reviews SET is_public = false WHERE id = :review_id"),
                        {"review_id": review_id}
                    )
                    logger.info(f"Review {review_id} automatically rejected with high confidence")
                
                await self.db.commit()
            else:
                logger.info(f"Review {review_id} passed moderation")
                
        except Exception as e:
            logger.error(f"Error during ML moderation of review {review_id}: {e}")
            # Откатываем транзакцию перед fallback
            try:
                await self.db.rollback()
            except Exception:
                pass
            
            # Fallback на простые правила при ошибке
            review_text_lower = review_text.lower()
            toxic_words = ["spam", "реклама", "мошенничество"]
            is_toxic = any(word in review_text_lower for word in toxic_words)
            
            if is_toxic or len(review_text.strip()) < 10:
                try:
                    await self.db.execute(
                        text("""
                        INSERT INTO moderation_queue (entity_type, entity_id, reason, status)
                        VALUES (:entity_type, :entity_id, :reason, :status)
                        """),
                        {
                            "entity_type": ModerationEntityType.REVIEW.value,
                            "entity_id": review_id,
                            "reason": "Fallback rules: potential spam or too short",
                            "status": ModerationStatus.PENDING.value
                        }
                    )
                    await self.db.commit()
                    logger.warning(f"Review {review_id} moderated using fallback rules")
                except Exception as fallback_error:
                    logger.error(f"Error in fallback moderation: {fallback_error}")
                    await self.db.rollback()
    
    async def report_review(self, review_id: int, user_id: int, reason: str):
        """Пожаловаться на отзыв"""
        await self.db.execute(
            text("""
            INSERT INTO moderation_queue (entity_type, entity_id, reason, status)
            VALUES (:entity_type, :entity_id, :reason, :status)
            """),
            {
                "status": ModerationStatus.PENDING.value,
                "entity_type": ModerationEntityType.REVIEW.value,
                "entity_id": review_id,
                "reason": f"Reported by user {user_id}: {reason}"
            }
        )
        await self.db.commit()
    
    def _generate_summary_cache_key(self, place_id: int, review_count: int) -> str:
        """Генерация ключа кэша для суммаризации"""
        key_data = f"review_summary:{place_id}:{review_count}"
        return hashlib.sha256(key_data.encode()).hexdigest()
    
    async def _invalidate_summary_cache(self, place_id: int):
        """Инвалидация кэша суммаризации для места
        
        Примечание: Ключ кэша включает количество отзывов, поэтому при создании
        нового отзыва количество изменится и ключ автоматически станет неактуальным.
        Однако для полной инвалидации удаляем все возможные ключи для этого места.
        """
        try:
            # Удаляем все ключи кэша для этого места
            # Поскольку ключ включает hash от place_id и review_count,
            # мы не можем точно определить ключи без перебора всех
            # В production лучше использовать Redis SCAN или хранить список ключей
            pattern = f"review_summary_cache:*"
            try:
                keys = redis_client.keys(pattern)
                if keys:
                    # Удаляем все ключи (в production это может быть медленно,
                    # но для большинства случаев приемлемо)
                    redis_client.delete(*keys)
                    logger.info(f"Invalidated summary cache for place {place_id} ({len(keys)} keys)")
            except Exception as keys_error:
                # Если keys() не работает (например, в некоторых конфигурациях Redis)
                logger.warning(f"Could not invalidate cache: {keys_error}")
        except Exception as e:
            logger.error(f"Error invalidating summary cache for place {place_id}: {e}")
    
    async def get_reviews_summary(self, place_id: int) -> ReviewSummary:
        """Получить суммаризацию отзывов для места с кэшированием"""
        # Получаем все публичные отзывы для места
        result = await self.db.execute(
            text("""
            SELECT id, place_id, user_id, rating, text, photos, is_public, created_at
            FROM reviews
            WHERE place_id = :place_id AND is_public = true
            ORDER BY created_at DESC
            """),
            {"place_id": place_id}
        )
        rows = result.fetchall()
        
        # Если отзывов нет, возвращаем пустую суммаризацию
        if not rows:
            return ReviewSummary(summary="", pros=[], cons=[])
        
        review_count = len(rows)
        
        # Проверяем кэш
        cache_key = self._generate_summary_cache_key(place_id, review_count)
        cached_summary = redis_client.get(f"review_summary_cache:{cache_key}")
        
        if cached_summary:
            try:
                summary_data = json.loads(cached_summary)
                logger.info(f"Retrieved summary from cache for place {place_id}")
                return ReviewSummary(**summary_data)
            except Exception as e:
                logger.warning(f"Error parsing cached summary: {e}")
        
        # Преобразуем отзывы в формат для LLM
        reviews_data = []
        for row in rows:
            if hasattr(row, '_mapping'):
                review_dict = dict(row._mapping)
            else:
                review_dict = dict(row)
            reviews_data.append({
                "rating": review_dict.get("rating"),
                "text": review_dict.get("text", "")
            })
        
        # Получаем суммаризацию через LLM
        llm_service = LLMService(self.db)
        summary_result = await llm_service.summarize_reviews(reviews_data)
        
        # Создаем объект ReviewSummary
        summary = ReviewSummary(
            summary=summary_result.get("summary", ""),
            pros=summary_result.get("pros", []),
            cons=summary_result.get("cons", [])
        )
        
        # Сохраняем в кэш (TTL 24 часа)
        try:
            redis_client.setex(
                f"review_summary_cache:{cache_key}",
                86400,  # 24 часа
                json.dumps(summary.model_dump())
            )
            logger.info(f"Cached summary for place {place_id}")
        except Exception as e:
            logger.error(f"Error caching summary: {e}")
        
        return summary
    
    async def upload_review_photo(self, file_content: bytes, filename: str, user_id: int) -> str:
        """
        Загрузить фото для отзыва
        
        Args:
            file_content: Содержимое файла в байтах
            filename: Имя файла
            user_id: ID пользователя
            
        Returns:
            URL загруженного файла
            
        Raises:
            FileValidationError: Если файл не прошел валидацию
        """
        # Валидация файла
        is_valid, error = validate_image_file(file_content, filename)
        if not is_valid:
            raise FileValidationError(error)
        
        # Санитизация имени файла
        sanitized_name = sanitize_filename(filename)
        
        # Генерируем уникальное имя файла
        file_ext = Path(sanitized_name).suffix
        unique_filename = f"{uuid.uuid4().hex}{file_ext}"
        
        # Создаем директорию для загрузок, если её нет
        upload_dir = Path(settings.UPLOAD_DIR)
        upload_dir.mkdir(parents=True, exist_ok=True)
        
        # Сохраняем файл
        file_path = upload_dir / unique_filename
        with open(file_path, 'wb') as f:
            f.write(file_content)
        
        # Генерируем URL для доступа к файлу
        file_url = f"{settings.UPLOAD_URL_PREFIX}/{unique_filename}"
        
        logger.info(f"File uploaded successfully: {unique_filename} by user {user_id}")
        
        return file_url

