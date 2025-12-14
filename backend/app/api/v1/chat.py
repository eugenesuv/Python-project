from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
import logging

from app.core.database import get_db
from app.core.dependencies import get_optional_user
from app.schemas.conversation import ChatRequest, ChatResponse
from app.models.user import User
from app.services.chat_service import ChatService

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/", response_model=ChatResponse)
async def chat(
    chat_request: ChatRequest,
    current_user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db)
):
    """Диалог с LLM для поиска мест"""
    user_id = current_user.id if current_user else None
    service = ChatService(db)
    
    try:
        response = await service.process_chat_message(
            message=chat_request.message,
            user_id=user_id,
            conversation_id=chat_request.conversation_id
        )
        return response
    except Exception as e:
        # Логируем ошибку для отладки
        logger.error(f"Error in chat endpoint: {str(e)}", exc_info=True)
        
        # Возвращаем более понятное сообщение об ошибке
        error_message = str(e)
        if "not configured" in error_message.lower() or "api_key" in error_message.lower():
            error_message = "Сервис AI не настроен. Пожалуйста, обратитесь к администратору."
        elif "connection" in error_message.lower() or "timeout" in error_message.lower():
            error_message = "Не удалось подключиться к сервису AI. Попробуйте позже."
        
        raise HTTPException(status_code=500, detail=error_message)

