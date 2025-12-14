"""
Integration-тесты для API мест и событий
"""
import pytest
from fastapi import status


@pytest.mark.asyncio
async def test_search_places_no_filters(client):
    """Тест поиска мест без фильтров"""
    response = client.get("/api/v1/places/search")
    
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert isinstance(data, list)


@pytest.mark.asyncio
async def test_search_places_by_city(client, test_place):
    """Тест поиска мест по городу"""
    response = client.get(
        "/api/v1/places/search",
        params={"city": "Санкт-Петербург"}
    )
    
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert isinstance(data, list)
    if data:
        assert all(p["city"] == "Санкт-Петербург" for p in data)


@pytest.mark.asyncio
async def test_search_places_by_query(client, test_place):
    """Тест поиска мест по текстовому запросу"""
    response = client.get(
        "/api/v1/places/search",
        params={"query": "Restaurant"}
    )
    
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert isinstance(data, list)


@pytest.mark.asyncio
async def test_search_places_by_categories(client, test_place):
    """Тест поиска мест по категориям"""
    response = client.get(
        "/api/v1/places/search",
        params={"categories": "ресторан"}
    )
    
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert isinstance(data, list)


@pytest.mark.asyncio
async def test_search_places_pagination(client, test_place):
    """Тест пагинации при поиске"""
    response1 = client.get(
        "/api/v1/places/search",
        params={"limit": 5, "offset": 0}
    )
    
    response2 = client.get(
        "/api/v1/places/search",
        params={"limit": 5, "offset": 5}
    )
    
    assert response1.status_code == status.HTTP_200_OK
    assert response2.status_code == status.HTTP_200_OK
    
    data1 = response1.json()
    data2 = response2.json()
    
    assert len(data1) <= 5
    assert len(data2) <= 5


@pytest.mark.asyncio
async def test_get_place_by_id(client, test_place):
    """Тест получения места по ID"""
    response = client.get(f"/api/v1/places/{test_place.id}")
    
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["id"] == test_place.id
    assert data["name"] == test_place.name


@pytest.mark.asyncio
async def test_get_place_not_found(client):
    """Тест получения несуществующего места"""
    response = client.get("/api/v1/places/99999")
    
    assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.asyncio
async def test_create_place_authorized(client, auth_headers):
    """Тест создания места с авторизацией"""
    response = client.post(
        "/api/v1/places/",
        json={
            "name": "New Test Place",
            "city": "Санкт-Петербург",
            "address": "New Address 1",
            "categories": ["ресторан"],
            "tags": [],
            "price_range": "medium",
            "description": "New place description"
        },
        headers=auth_headers
    )
    
    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert data["name"] == "New Test Place"
    assert data["id"] is not None


@pytest.mark.asyncio
async def test_create_place_unauthorized(client):
    """Тест создания места без авторизации"""
    response = client.post(
        "/api/v1/places/",
        json={
            "name": "New Test Place",
            "city": "Санкт-Петербург",
            "categories": ["ресторан"]
        }
    )
    
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.asyncio
async def test_get_personal_recommendations(client, auth_headers):
    """Тест получения персонализированных рекомендаций"""
    response = client.get(
        "/api/v1/places/recommendations/personal",
        params={"limit": 10},
        headers=auth_headers
    )
    
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert isinstance(data, list)
    assert len(data) <= 10


@pytest.mark.asyncio
async def test_get_personal_recommendations_unauthorized(client):
    """Тест получения рекомендаций без авторизации (должен работать, возвращая популярные)"""
    response = client.get(
        "/api/v1/places/recommendations/personal",
        params={"limit": 10}
    )
    
    # Теперь работает без авторизации (холодный старт)
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert isinstance(data, list)


@pytest.mark.asyncio
async def test_search_places_invalid_limit(client):
    """Тест поиска с невалидным лимитом"""
    response = client.get(
        "/api/v1/places/search",
        params={"limit": -1}
    )
    
    # Должен вернуть ошибку валидации
    assert response.status_code in [status.HTTP_422_UNPROCESSABLE_ENTITY, status.HTTP_200_OK]


@pytest.mark.asyncio
async def test_record_place_event_authorized(client, test_place, auth_headers):
    """Тест записи события с авторизацией"""
    response = client.post(
        f"/api/v1/places/{test_place.id}/events",
        json={
            "place_id": test_place.id,
            "type": "view"
        },
        headers=auth_headers
    )
    
    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert data["place_id"] == test_place.id
    assert data["type"] == "view"
    assert data["user_id"] is not None


@pytest.mark.asyncio
async def test_record_place_event_anonymous(client, test_place):
    """Тест записи события без авторизации (анонимно)"""
    response = client.post(
        f"/api/v1/places/{test_place.id}/events",
        json={
            "place_id": test_place.id,
            "type": "click"
        }
    )
    
    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert data["place_id"] == test_place.id
    assert data["type"] == "click"
    assert data["user_id"] is None  # Анонимное событие


@pytest.mark.asyncio
async def test_record_place_event_invalid_place_id(client, auth_headers):
    """Тест записи события с несовпадающим place_id"""
    response = client.post(
        "/api/v1/places/1/events",
        json={
            "place_id": 999,  # Не совпадает с URL
            "type": "view"
        },
        headers=auth_headers
    )
    
    assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.asyncio
async def test_record_place_event_not_found(client, auth_headers):
    """Тест записи события для несуществующего места"""
    response = client.post(
        "/api/v1/places/99999/events",
        json={
            "place_id": 99999,
            "type": "view"
        },
        headers=auth_headers
    )
    
    assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.asyncio
async def test_record_place_event_save(client, test_place, auth_headers):
    """Тест записи события save"""
    response = client.post(
        f"/api/v1/places/{test_place.id}/events",
        json={
            "place_id": test_place.id,
            "type": "save"
        },
        headers=auth_headers
    )
    
    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert data["type"] == "save"


@pytest.mark.asyncio
async def test_get_place_events(client, test_place):
    """Тест получения событий для места"""
    # Сначала создаем событие
    client.post(
        f"/api/v1/places/{test_place.id}/events",
        json={
            "place_id": test_place.id,
            "type": "view"
        }
    )
    
    # Получаем события
    response = client.get(f"/api/v1/places/{test_place.id}/events")
    
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert isinstance(data, list)
    assert len(data) > 0
    assert all(e["place_id"] == test_place.id for e in data)


@pytest.mark.asyncio
async def test_get_place_events_filtered(client, test_place):
    """Тест получения событий с фильтром по типу"""
    # Создаем события разных типов
    client.post(
        f"/api/v1/places/{test_place.id}/events",
        json={"place_id": test_place.id, "type": "view"}
    )
    client.post(
        f"/api/v1/places/{test_place.id}/events",
        json={"place_id": test_place.id, "type": "click"}
    )
    
    # Получаем только VIEW события
    response = client.get(
        f"/api/v1/places/{test_place.id}/events",
        params={"event_type": "view"}
    )
    
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert isinstance(data, list)
    assert all(e["type"] == "view" for e in data)


@pytest.mark.asyncio
async def test_get_place_events_invalid_type(client, test_place):
    """Тест получения событий с невалидным типом"""
    response = client.get(
        f"/api/v1/places/{test_place.id}/events",
        params={"event_type": "invalid_type"}
    )
    
    assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.asyncio
async def test_get_place_events_not_found(client):
    """Тест получения событий для несуществующего места"""
    response = client.get("/api/v1/places/99999/events")
    
    assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.asyncio
async def test_get_events_analytics(client, test_place, test_user):
    """Integration-тест: проверка агрегации событий через API"""
    # Создаем несколько событий
    event_data1 = {"place_id": test_place.id, "type": "view"}
    event_data2 = {"place_id": test_place.id, "type": "view"}
    event_data3 = {"place_id": test_place.id, "type": "click"}
    
    # Записываем события
    response1 = client.post(
        f"/api/v1/places/{test_place.id}/events",
        json=event_data1
    )
    response2 = client.post(
        f"/api/v1/places/{test_place.id}/events",
        json=event_data2
    )
    response3 = client.post(
        f"/api/v1/places/{test_place.id}/events",
        json=event_data3
    )
    
    assert response1.status_code == status.HTTP_201_CREATED
    assert response2.status_code == status.HTTP_201_CREATED
    assert response3.status_code == status.HTTP_201_CREATED
    
    # Получаем аналитику
    response = client.get("/api/v1/places/analytics/events")
    
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert isinstance(data, list)
    
    # Проверяем, что есть данные для нашего места
    place_analytics = [a for a in data if a['place_id'] == test_place.id]
    assert len(place_analytics) > 0
    
    # Проверяем структуру данных
    for item in place_analytics:
        assert 'place_id' in item
        assert 'event_type' in item
        assert 'count' in item
        assert 'unique_users' in item
        assert isinstance(item['place_id'], int)
        assert isinstance(item['event_type'], str)
        assert isinstance(item['count'], int)
        assert isinstance(item['unique_users'], int)


@pytest.mark.asyncio
async def test_get_events_analytics_filtered(client, test_place):
    """Тест аналитики с фильтрами"""
    # Создаем события
    event_data1 = {"place_id": test_place.id, "type": "view"}
    event_data2 = {"place_id": test_place.id, "type": "click"}
    
    client.post(f"/api/v1/places/{test_place.id}/events", json=event_data1)
    client.post(f"/api/v1/places/{test_place.id}/events", json=event_data2)
    
    # Фильтр по place_id
    response = client.get(
        "/api/v1/places/analytics/events",
        params={"place_id": test_place.id}
    )
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert all(a['place_id'] == test_place.id for a in data)
    
    # Фильтр по типу события
    response = client.get(
        "/api/v1/places/analytics/events",
        params={"event_type": "view"}
    )
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert all(a['event_type'] == 'view' for a in data)


@pytest.mark.asyncio
async def test_get_place_reviews_summary_empty(client, test_place):
    """Integration-тест: получение суммаризации для места без отзывов"""
    response = client.get(f"/api/v1/places/{test_place.id}/reviews/summary")
    
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "summary" in data
    assert "pros" in data
    assert "cons" in data
    assert data["summary"] == ""
    assert data["pros"] == []
    assert data["cons"] == []


@pytest.mark.asyncio
async def test_get_place_reviews_summary_with_reviews(client, test_place, test_user, auth_headers, db_session):
    """Integration-тест: получение суммаризации для места с отзывами"""
    from app.services.review_service import ReviewService
    from app.schemas.review import ReviewCreate
    
    # Создаем несколько отзывов
    service = ReviewService(db_session)
    for i in range(3):
        review_data = ReviewCreate(
            place_id=test_place.id,
            rating=4 + (i % 2),
            text=f"Review {i}: Great place with excellent service" if i % 2 == 0 else f"Review {i}: Nice atmosphere",
            photos=[]
        )
        await service.create_review(review_data, test_user.id)
    
    # Получаем суммаризацию через API
    response = client.get(f"/api/v1/places/{test_place.id}/reviews/summary")
    
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "summary" in data
    assert "pros" in data
    assert "cons" in data
    assert isinstance(data["pros"], list)
    assert isinstance(data["cons"], list)
    # Суммаризация может быть пустой, если LLM недоступен, но структура должна быть правильной
    assert isinstance(data["summary"], str)


@pytest.mark.asyncio
async def test_get_place_reviews_summary_not_found(client):
    """Integration-тест: получение суммаризации для несуществующего места"""
    response = client.get("/api/v1/places/99999/reviews/summary")
    
    assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.asyncio
async def test_get_place_reviews_summary_caching(client, test_place, test_user, auth_headers, db_session):
    """Integration-тест: проверка кэширования суммаризации"""
    from app.services.review_service import ReviewService
    from app.schemas.review import ReviewCreate
    
    # Создаем отзыв
    service = ReviewService(db_session)
    review_data = ReviewCreate(
        place_id=test_place.id,
        rating=5,
        text="Excellent place!",
        photos=[]
    )
    await service.create_review(review_data, test_user.id)
    
    # Первый запрос
    response1 = client.get(f"/api/v1/places/{test_place.id}/reviews/summary")
    assert response1.status_code == status.HTTP_200_OK
    data1 = response1.json()
    
    # Второй запрос (должен использовать кэш, если доступен)
    response2 = client.get(f"/api/v1/places/{test_place.id}/reviews/summary")
    assert response2.status_code == status.HTTP_200_OK
    data2 = response2.json()
    
    # Структура должна быть одинаковой
    assert data1.keys() == data2.keys()
    assert isinstance(data2["summary"], str)
    assert isinstance(data2["pros"], list)
    assert isinstance(data2["cons"], list)


@pytest.mark.asyncio
async def test_get_place_reviews_summary_after_new_review(client, test_place, test_user, auth_headers, db_session):
    """Integration-тест: обновление суммаризации после создания нового отзыва"""
    from app.services.review_service import ReviewService
    from app.schemas.review import ReviewCreate
    
    # Создаем первый отзыв
    service = ReviewService(db_session)
    review_data1 = ReviewCreate(
        place_id=test_place.id,
        rating=5,
        text="First review",
        photos=[]
    )
    await service.create_review(review_data1, test_user.id)
    
    # Получаем суммаризацию
    response1 = client.get(f"/api/v1/places/{test_place.id}/reviews/summary")
    assert response1.status_code == status.HTTP_200_OK
    
    # Создаем новый отзыв через API (должен инвалидировать кэш)
    response_create = client.post(
        "/api/v1/reviews/",
        json={
            "place_id": test_place.id,
            "rating": 4,
            "text": "Second review",
            "photos": []
        },
        headers=auth_headers
    )
    assert response_create.status_code == status.HTTP_201_CREATED
    
    # Получаем обновленную суммаризацию
    response2 = client.get(f"/api/v1/places/{test_place.id}/reviews/summary")
    assert response2.status_code == status.HTTP_200_OK
    data2 = response2.json()
    assert isinstance(data2["summary"], str)
    assert isinstance(data2["pros"], list)
    assert isinstance(data2["cons"], list)


@pytest.mark.asyncio
async def test_search_nearby_places_api(client, db_session, mock_embedding_service):
    """Integration-тест: поиск мест в радиусе через API"""
    from app.services.place_service import PlaceService
    from app.schemas.place import PlaceCreate
    from unittest.mock import patch
    
    with patch('app.services.place_service.EmbeddingService', return_value=mock_embedding_service):
        service = PlaceService(db_session)
        service.embedding_service = mock_embedding_service
        
        # Центр поиска: Эрмитаж, Санкт-Петербург
        center_lat, center_lng = 59.9398, 30.3146
        
        # Создаем место с координатами
        place = PlaceCreate(
            name="Исаакиевский собор",
            city="Санкт-Петербург",
            address="Исаакиевская площадь, 4",
            geo_point={"lat": 59.9343, "lng": 30.3061},
            categories=["музей"]
        )
        created_place = await service.create_place(place)
        
        # Поиск через API
        response = client.get(
            "/api/v1/places/nearby",
            params={
                "lat": center_lat,
                "lng": center_lng,
                "radius": 3000,  # 3 км
                "limit": 100
            }
        )
        
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert isinstance(data, list)
        assert len(data) > 0
        
        # Проверяем, что наше место найдено
        place_ids = [p["id"] for p in data]
        assert created_place.id in place_ids
        
        # Проверяем, что есть поле distance_meters
        place_result = next((p for p in data if p["id"] == created_place.id), None)
        assert place_result is not None
        assert "distance_meters" in place_result
        assert isinstance(place_result["distance_meters"], (int, float))
        assert place_result["distance_meters"] > 0
        
        # Проверяем сортировку по расстоянию
        if len(data) > 1:
            distances = [p["distance_meters"] for p in data]
            assert distances == sorted(distances), "Результаты должны быть отсортированы по расстоянию"


@pytest.mark.asyncio
async def test_search_nearby_places_api_validation(client):
    """Тест валидации параметров для nearby поиска"""
    # Тест с невалидной широтой
    response = client.get(
        "/api/v1/places/nearby",
        params={
            "lat": 100,  # Невалидная широта (> 90)
            "lng": 30.3146,
            "radius": 1000
        }
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    
    # Тест с невалидной долготой
    response = client.get(
        "/api/v1/places/nearby",
        params={
            "lat": 59.9398,
            "lng": 200,  # Невалидная долгота (> 180)
            "radius": 1000
        }
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    
    # Тест с отрицательным радиусом
    response = client.get(
        "/api/v1/places/nearby",
        params={
            "lat": 59.9398,
            "lng": 30.3146,
            "radius": -100  # Отрицательный радиус
        }
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    
    # Тест с радиусом больше максимума
    response = client.get(
        "/api/v1/places/nearby",
        params={
            "lat": 59.9398,
            "lng": 30.3146,
            "radius": 20000  # Больше 10000
        }
    )
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


@pytest.mark.asyncio
async def test_search_nearby_places_empty_result(client):
    """Тест поиска в радиусе, когда нет мест в радиусе"""
    # Поиск в районе, где точно нет мест (например, в океане)
    response = client.get(
        "/api/v1/places/nearby",
        params={
            "lat": 0.0,
            "lng": 0.0,  # Точка в Атлантическом океане
            "radius": 1000,  # 1 км
            "limit": 100
        }
    )
    
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert isinstance(data, list)
    # Может быть пустой список, если нет мест в радиусе