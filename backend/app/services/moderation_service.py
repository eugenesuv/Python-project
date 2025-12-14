from typing import List, Dict, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text
from datetime import datetime
import logging
from app.schemas.moderation import ModerationQueueResponse
from app.models.moderation import ModerationQueue
from app.models.enums import ModerationStatus
from app.models.ml_models import get_moderation_model

logger = logging.getLogger(__name__)


class ModerationService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.ml_model = get_moderation_model()
    
    async def classify_content(
        self, 
        text: str, 
        confidence_threshold: float = 0.7
    ) -> Dict:
        """
        Классификация контента с помощью ML модели
        
        Args:
            text: Текст для классификации
            confidence_threshold: Порог уверенности для автоматического отклонения
            
        Returns:
            Результаты классификации
        """
        try:
            result = self.ml_model.classify(text, confidence_threshold)
            logger.info(
                f"Content classified: toxic={result['is_toxic']}, "
                f"spam={result['is_spam']}, ad={result['is_advertisement']}, "
                f"confidence={result['confidence']:.2f}"
            )
            return result
        except Exception as e:
            logger.error(f"Error in ML classification: {e}")
            # Fallback на простые правила
            return self.ml_model._fallback_classification(text)
    
    async def get_queue(
        self, 
        limit: int = 50,
        entity_type: Optional[str] = None,
        status: Optional[str] = None
    ) -> List[ModerationQueueResponse]:
        """Получить очередь модерации с фильтрами"""
        # Строим WHERE условия динамически
        where_conditions = []
        params = {"limit": limit}
        
        if status:
            where_conditions.append("status = :status")
            params["status"] = status
        else:
            # По умолчанию показываем только pending
            where_conditions.append("status = 'pending'")
        
        if entity_type:
            where_conditions.append("entity_type = :entity_type")
            params["entity_type"] = entity_type
        
        where_clause = " AND ".join(where_conditions) if where_conditions else "1=1"
        
        result = await self.db.execute(
            text(f"""
            SELECT id, entity_type, entity_id, reason, status, created_at, reviewed_by, reviewed_at
            FROM moderation_queue
            WHERE {where_clause}
            ORDER BY created_at ASC
            LIMIT :limit
            """),
            params
        )
        rows = result.fetchall()
        queue = []
        for row in rows:
            if hasattr(row, '_mapping'):
                row_dict = dict(row._mapping)
            else:
                row_dict = dict(row)
            queue.append(ModerationQueueResponse(**row_dict))
        return queue
    
    async def resolve_moderation(
        self,
        moderation_id: int,
        status: ModerationStatus,
        reviewer_id: int,
        comment: str = None
    ):
        """Разрешить задачу модерации"""
        await self.db.execute(
            text("""
            UPDATE moderation_queue
            SET status = :status,
                reviewed_by = :reviewer_id,
                reviewed_at = NOW()
            WHERE id = :moderation_id
            """),
            {
                "moderation_id": moderation_id,
                "status": status.value,
                "reviewer_id": reviewer_id
            }
        )
        
        # Если отклонено, скрываем контент
        if status == ModerationStatus.REJECTED:
            # Получаем информацию о сущности
            result = await self.db.execute(
                text("SELECT entity_type, entity_id FROM moderation_queue WHERE id = :moderation_id"),
                {"moderation_id": moderation_id}
            )
            mod = result.fetchone()
            
            if mod:
                if hasattr(mod, '_mapping'):
                    mod_dict = dict(mod._mapping)
                else:
                    mod_dict = dict(mod)
                
                entity_type = mod_dict.get("entity_type")
                entity_id = mod_dict.get("entity_id")
                
                if entity_type == "review":
                    await self.db.execute(
                        text("UPDATE reviews SET is_public = false WHERE id = :entity_id"),
                        {"entity_id": entity_id}
                    )
                elif entity_type == "place":
                    await self.db.execute(
                        text("UPDATE places SET is_active = false WHERE id = :entity_id"),
                        {"entity_id": entity_id}
                    )
        
        await self.db.commit()

