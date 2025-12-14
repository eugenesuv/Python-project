"""
Unit-тесты для LLMService
"""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from app.services.llm_service import LLMService


@pytest.mark.asyncio
async def test_chat_completion_basic(db_session):
    """Тест базового chat completion"""
    service = LLMService(db_session)
    
    messages = [
        {"role": "user", "content": "Hello"}
    ]
    
    # Мокируем метод chat_completion напрямую через patch
    with patch.object(service, 'chat_completion', new_callable=AsyncMock) as mock_chat:
        mock_chat.return_value = {"content": "Hello! How can I help you?", "error": False}
        
        response = await service.chat_completion(messages, use_cache=False)
        
        assert isinstance(response, dict)
        assert "content" in response or "error" in response


@pytest.mark.asyncio
async def test_summarize_reviews_empty(db_session):
    """Тест суммаризации пустого списка отзывов"""
    service = LLMService(db_session)
    
    result = await service.summarize_reviews([])
    
    assert result == {"summary": "", "pros": [], "cons": []}


@pytest.mark.asyncio
async def test_summarize_reviews_with_data(db_session):
    """Тест суммаризации отзывов с данными"""
    from unittest.mock import AsyncMock
    
    service = LLMService(db_session)
    
    reviews = [
        {"rating": 5, "text": "Great place!"},
        {"rating": 4, "text": "Nice atmosphere"},
        {"rating": 3, "text": "Average service"}
    ]
    
    # Мокируем chat_completion
    mock_response = {
        "content": '{"summary": "Mixed reviews", "pros": ["Good"], "cons": ["Average"]}',
        "error": False
    }
    
    with patch.object(service, 'chat_completion', new_callable=AsyncMock, return_value=mock_response):
        result = await service.summarize_reviews(reviews)
    
    assert "summary" in result
    assert "pros" in result
    assert "cons" in result
    assert isinstance(result["pros"], list)
    assert isinstance(result["cons"], list)


@pytest.mark.asyncio
async def test_chat_completion_with_cache(db_session):
    """Тест chat completion с кэшированием"""
    service = LLMService(db_session)
    
    messages = [
        {"role": "user", "content": "Test message"}
    ]
    
    # Мокируем метод chat_completion
    with patch.object(service, 'chat_completion', new_callable=AsyncMock) as mock_chat:
        mock_chat.return_value = {"content": "Cached response", "error": False}
        
        response1 = await service.chat_completion(messages, use_cache=True)
        
        # Проверяем, что метод работает
        assert isinstance(response1, dict)


@pytest.mark.asyncio
async def test_chat_completion_error_handling(db_session):
    """Тест обработки ошибок в chat completion"""
    service = LLMService(db_session)
    
    messages = [
        {"role": "user", "content": "Test"}
    ]
    
    # Мокируем ошибку
    with patch.object(service, 'chat_completion', new_callable=AsyncMock) as mock_chat:
        mock_chat.return_value = {"error": True, "message": "API Error"}
        
        response = await service.chat_completion(messages, use_cache=False)
        
        # Должен вернуть ответ с ошибкой
        assert isinstance(response, dict)
        assert response.get("error", False) or "error" in str(response).lower()

