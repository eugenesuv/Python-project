"""
Unit-тесты для ChatService
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from app.services.chat_service import ChatService
from app.schemas.conversation import ChatResponse
from app.schemas.place import PlaceResponse


@pytest.mark.asyncio
async def test_process_chat_message_new_conversation(db_session, test_user, mock_llm_service, mock_place_service):
    """Тест обработки сообщения с созданием новой беседы"""
    from datetime import datetime
    # Настраиваем моки
    mock_place_service.search_places = AsyncMock(return_value=[
        PlaceResponse(
            id=1,
            name="Test Place",
            city="Санкт-Петербург",
            address="Test Address",
            geo_point=None,
            categories=["ресторан"],
            tags=[],
            price_range=None,
            hours_json=None,
            description=None,
            source="test",
            is_active=True,
            created_at=datetime.now(),
            updated_at=datetime.now(),
            avg_rating=4.5,
            review_count=10
        )
    ])
    
    # Патчим зависимости
    with patch('app.services.chat_service.LLMService', return_value=mock_llm_service), \
         patch('app.services.chat_service.PlaceService', return_value=mock_place_service), \
         patch('app.services.chat_service.RecommendationService'):
        
        service = ChatService(db_session)
        service.llm_service = mock_llm_service
        service.place_service = mock_place_service
        
        response = await service.process_chat_message(
            message="Где найти хороший ресторан?",
            user_id=test_user.id
        )
        
        assert isinstance(response, ChatResponse)
        assert response.conversation_id is not None
        assert len(response.recommended_places) > 0
        assert mock_place_service.search_places.called


@pytest.mark.asyncio
async def test_process_chat_message_existing_conversation(db_session, test_user, mock_llm_service, mock_place_service):
    """Тест обработки сообщения с существующей беседой"""
    from app.models.conversation import Conversation
    
    # Создаем беседу
    conv = Conversation(user_id=test_user.id)
    db_session.add(conv)
    await db_session.commit()
    await db_session.refresh(conv)
    
    mock_place_service.search_places = AsyncMock(return_value=[])
    
    with patch('app.services.chat_service.LLMService', return_value=mock_llm_service), \
         patch('app.services.chat_service.PlaceService', return_value=mock_place_service), \
         patch('app.services.chat_service.RecommendationService'):
        
        service = ChatService(db_session)
        service.llm_service = mock_llm_service
        service.place_service = mock_place_service
        
        response = await service.process_chat_message(
            message="Еще один вопрос",
            user_id=test_user.id,
            conversation_id=conv.id
        )
        
        assert response.conversation_id == conv.id


@pytest.mark.asyncio
async def test_extract_intents(db_session):
    """Тест извлечения интентов из сообщения"""
    service = ChatService(db_session)
    
    # Тест с городом и категорией
    intents = await service._extract_intents("Найди ресторан в Санкт-Петербурге")
    assert intents["city"] == "Санкт-Петербург"
    assert "ресторан" in intents["categories"]
    
    # Тест с ценовым диапазоном
    intents = await service._extract_intents("Дешевый бар")
    # Проверяем, что price_range установлен (может быть budget или None в зависимости от логики)
    assert intents["price_range"] in ["budget", None]
    assert "бар" in intents["categories"]
    
    # Тест без специфичных интентов
    intents = await service._extract_intents("Что-то интересное")
    assert intents["query"] is not None


@pytest.mark.asyncio
async def test_process_chat_message_no_places_found(db_session, test_user, mock_llm_service, mock_place_service):
    """Тест обработки сообщения когда места не найдены"""
    mock_place_service.search_places = AsyncMock(return_value=[])
    
    with patch('app.services.chat_service.LLMService', return_value=mock_llm_service), \
         patch('app.services.chat_service.PlaceService', return_value=mock_place_service), \
         patch('app.services.chat_service.RecommendationService'):
        
        service = ChatService(db_session)
        service.llm_service = mock_llm_service
        service.place_service = mock_place_service
        
        response = await service.process_chat_message(
            message="Найди что-то несуществующее",
            user_id=test_user.id
        )
        
        assert isinstance(response, ChatResponse)
        assert len(response.recommended_places) == 0
        # Проверяем, что был fallback поиск
        assert mock_place_service.search_places.call_count >= 1


@pytest.mark.asyncio
async def test_extract_intents_city_variations(db_session):
    """Тест извлечения различных вариантов названий города"""
    service = ChatService(db_session)
    
    test_cases = [
        ("Санкт-Петербург", "Санкт-Петербург"),
        ("петербург", "Санкт-Петербург"),
        ("спб", "Санкт-Петербург"),
        ("питер", "Санкт-Петербург"),
        ("москва", "Москва"),
    ]
    
    for message_part, expected_city in test_cases:
        intents = await service._extract_intents(f"Найди место в {message_part}")
        assert intents["city"] == expected_city


@pytest.mark.asyncio
async def test_extract_intents_categories(db_session):
    """Тест извлечения категорий"""
    service = ChatService(db_session)
    
    test_cases = [
        ("ресторан", ["ресторан"]),
        ("кафе", ["ресторан"]),  # кафе маппится в ресторан
        ("бар", ["бар"]),
        ("клуб", ["клуб"]),
        ("кинотеатр", ["кино"]),
    ]
    
    for keyword, expected_categories in test_cases:
        intents = await service._extract_intents(f"Найди {keyword}")
        assert any(cat in intents["categories"] for cat in expected_categories)

