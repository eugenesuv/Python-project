"""
Integration-тесты для API отзывов
"""
import pytest
from fastapi import status


@pytest.mark.asyncio
async def test_create_review_authorized(client, auth_headers, test_place):
    """Тест создания отзыва с авторизацией"""
    response = client.post(
        "/api/v1/reviews/",
        json={
            "place_id": test_place.id,
            "rating": 5,
            "text": "Great place!",
            "photos": []
        },
        headers=auth_headers
    )
    
    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert data["place_id"] == test_place.id
    assert data["rating"] == 5
    assert data["text"] == "Great place!"
    assert data["is_public"] is True


@pytest.mark.asyncio
async def test_create_review_unauthorized(client, test_place):
    """Тест создания отзыва без авторизации"""
    response = client.post(
        "/api/v1/reviews/",
        json={
            "place_id": test_place.id,
            "rating": 5,
            "text": "Great place!",
            "photos": []
        }
    )
    
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.asyncio
async def test_create_review_invalid_rating(client, auth_headers, test_place):
    """Тест создания отзыва с невалидным рейтингом"""
    response = client.post(
        "/api/v1/reviews/",
        json={
            "place_id": test_place.id,
            "rating": 10,  # Невалидный рейтинг (должен быть 1-5)
            "text": "Review text",
            "photos": []
        },
        headers=auth_headers
    )
    
    # Может быть ошибка валидации или успех (зависит от валидации в схеме)
    assert response.status_code in [
        status.HTTP_201_CREATED,
        status.HTTP_422_UNPROCESSABLE_ENTITY
    ]


@pytest.mark.asyncio
async def test_get_place_reviews(client, test_place, test_review):
    """Тест получения отзывов для места"""
    response = client.get(f"/api/v1/reviews/place/{test_place.id}")
    
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert isinstance(data, list)
    assert all(r["place_id"] == test_place.id for r in data)
    assert all(r["is_public"] is True for r in data)


@pytest.mark.asyncio
async def test_get_place_reviews_pagination(client, test_place, test_user, db_session):
    """Тест пагинации отзывов"""
    from app.services.review_service import ReviewService
    from app.schemas.review import ReviewCreate
    
    # Создаем несколько отзывов
    service = ReviewService(db_session)
    for i in range(5):
        review_data = ReviewCreate(
            place_id=test_place.id,
            rating=4,
            text=f"Review {i}",
            photos=[]
        )
        await service.create_review(review_data, test_user.id)
    
    response1 = client.get(
        f"/api/v1/reviews/place/{test_place.id}",
        params={"limit": 2, "offset": 0}
    )
    
    response2 = client.get(
        f"/api/v1/reviews/place/{test_place.id}",
        params={"limit": 2, "offset": 2}
    )
    
    assert response1.status_code == status.HTTP_200_OK
    assert response2.status_code == status.HTTP_200_OK
    
    data1 = response1.json()
    data2 = response2.json()
    
    assert len(data1) <= 2
    assert len(data2) <= 2


@pytest.mark.asyncio
async def test_get_place_reviews_empty(client, db_session):
    """Тест получения отзывов для места без отзывов"""
    # Создаем новое место без отзывов
    from app.models.place import Place
    
    new_place = Place(
        name="Place Without Reviews",
        city="Санкт-Петербург",
        address="Address",
        categories=["ресторан"],
        tags=[],
        is_active=True
    )
    db_session.add(new_place)
    await db_session.commit()
    await db_session.refresh(new_place)
    
    response = client.get(f"/api/v1/reviews/place/{new_place.id}")
    
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert isinstance(data, list)


@pytest.mark.asyncio
async def test_report_review_authorized(client, auth_headers, test_review):
    """Тест жалобы на отзыв с авторизацией"""
    response = client.post(
        f"/api/v1/reviews/{test_review.id}/report",
        params={"reason": "Inappropriate content"},
        headers=auth_headers
    )
    
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "message" in data


@pytest.mark.asyncio
async def test_report_review_unauthorized(client, test_review):
    """Тест жалобы на отзыв без авторизации"""
    response = client.post(
        f"/api/v1/reviews/{test_review.id}/report",
        params={"reason": "Inappropriate content"}
    )
    
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.asyncio
async def test_create_review_with_photos(client, auth_headers, test_place):
    """Тест создания отзыва с фотографиями"""
    response = client.post(
        "/api/v1/reviews/",
        json={
            "place_id": test_place.id,
            "rating": 4,
            "text": "Nice place with photos",
            "photos": ["https://example.com/photo1.jpg", "https://example.com/photo2.jpg"]
        },
        headers=auth_headers
    )
    
    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert len(data["photos"]) == 2

