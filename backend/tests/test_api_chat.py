"""
Integration-тесты для API чата
"""
import pytest
from fastapi import status
from unittest.mock import patch, AsyncMock


@pytest.mark.asyncio
async def test_chat_message_unauthorized(client):
    """Тест отправки сообщения в чат без авторизации (должно работать)"""
    with patch('app.api.v1.chat.ChatService') as mock_service:
        mock_service_instance = AsyncMock()
        mock_service.return_value = mock_service_instance
        mock_service_instance.process_chat_message = AsyncMock(return_value={
            "response": "Test response",
            "conversation_id": 1,
            "recommended_places": [],
            "explanation": "Found 0 places"
        })
        
        response = client.post(
            "/api/v1/chat/",
            json={
                "message": "Найди ресторан"
            }
        )
        
        # Чат должен работать без авторизации
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "response" in data


@pytest.mark.asyncio
async def test_chat_message_authorized(client, auth_headers):
    """Тест отправки сообщения в чат с авторизацией"""
    with patch('app.api.v1.chat.ChatService') as mock_service:
        mock_service_instance = AsyncMock()
        mock_service.return_value = mock_service_instance
        mock_service_instance.process_chat_message = AsyncMock(return_value={
            "response": "Test response",
            "conversation_id": 1,
            "recommended_places": [],
            "explanation": "Found 0 places"
        })
        
        response = client.post(
            "/api/v1/chat/",
            json={
                "message": "Найди ресторан",
                "conversation_id": None
            },
            headers=auth_headers
        )
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "response" in data
        assert "conversation_id" in data


@pytest.mark.asyncio
async def test_chat_message_with_conversation_id(client, auth_headers):
    """Тест отправки сообщения с существующим conversation_id"""
    with patch('app.api.v1.chat.ChatService') as mock_service:
        mock_service_instance = AsyncMock()
        mock_service.return_value = mock_service_instance
        mock_service_instance.process_chat_message = AsyncMock(return_value={
            "response": "Test response",
            "conversation_id": 5,
            "recommended_places": [],
            "explanation": "Found 0 places"
        })
        
        response = client.post(
            "/api/v1/chat/",
            json={
                "message": "Еще один вопрос",
                "conversation_id": 5
            },
            headers=auth_headers
        )
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["conversation_id"] == 5


@pytest.mark.asyncio
async def test_chat_message_empty(client):
    """Тест отправки пустого сообщения"""
    response = client.post(
        "/api/v1/chat/",
        json={
            "message": ""
        }
    )
    
    # Может быть ошибка валидации или успех (зависит от валидации)
    assert response.status_code in [
        status.HTTP_200_OK,
        status.HTTP_422_UNPROCESSABLE_ENTITY
    ]


@pytest.mark.asyncio
async def test_chat_message_long_text(client):
    """Тест отправки очень длинного сообщения"""
    long_message = "A" * 10000
    
    with patch('app.api.v1.chat.ChatService') as mock_service:
        mock_service_instance = AsyncMock()
        mock_service.return_value = mock_service_instance
        mock_service_instance.process_chat_message = AsyncMock(return_value={
            "response": "Test response",
            "conversation_id": 1,
            "recommended_places": [],
            "explanation": "Found 0 places"
        })
        
        response = client.post(
            "/api/v1/chat/",
            json={
                "message": long_message
            }
        )
        
        # Должен обработать или вернуть ошибку валидации
        assert response.status_code in [
            status.HTTP_200_OK,
            status.HTTP_422_UNPROCESSABLE_ENTITY
        ]




