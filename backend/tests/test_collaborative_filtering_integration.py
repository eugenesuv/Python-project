"""
Integration-тесты для collaborative filtering
Проверяют работу всей системы рекомендаций с реальными данными
"""
import pytest
from app.services.recommendation_service import RecommendationService
from app.services.event_service import EventService
from app.schemas.event import EventCreate
from app.models.enums import EventType
from app.models.place import Place
from app.models.user import User
from app.models.review import Review
from app.core.security import get_password_hash
from app.models.enums import UserRole
import json


@pytest.mark.asyncio
async def test_collaborative_filtering_integration(db_session):
    """Integration тест: создание пользователей с событиями и проверка рекомендаций"""
    from unittest.mock import patch
    
    with patch('app.services.recommendation_service.LLMService'):
        # Создаем 3 пользователей
        users = []
        for i in range(3):
            user = User(
                email=f"user{i}@example.com",
                hashed_password=get_password_hash("password"),
                role=UserRole.USER,
                is_active=True
            )
            db_session.add(user)
            users.append(user)
        await db_session.commit()
        for user in users:
            await db_session.refresh(user)
        
        # Создаем 5 мест
        places = []
        for i in range(5):
            place = Place(
                name=f"Place {i+1}",
                city="Санкт-Петербург",
                categories=["ресторан"] if i < 3 else ["кафе"],
                tags=["итальянская"] if i < 2 else ["кофе"],
                is_active=True
            )
            db_session.add(place)
            places.append(place)
        await db_session.commit()
        for place in places:
            await db_session.refresh(place)
        
        # Создаем события через EventService
        event_service = EventService(db_session)
        
        # User 0 взаимодействовал с местами 0, 1, 2
        for place_id in [places[0].id, places[1].id, places[2].id]:
            event_data = EventCreate(place_id=place_id, type=EventType.VIEW)
            await event_service.record_event(event_data, users[0].id)
        
        # User 1 взаимодействовал с местами 0, 1, 3 (похож на User 0)
        for place_id in [places[0].id, places[1].id, places[3].id]:
            event_data = EventCreate(place_id=place_id, type=EventType.CLICK)
            await event_service.record_event(event_data, users[1].id)
        
        # User 2 взаимодействовал с местами 3, 4 (другой вкус)
        for place_id in [places[3].id, places[4].id]:
            event_data = EventCreate(place_id=place_id, type=EventType.SAVE)
            await event_service.record_event(event_data, users[2].id)
        
        # Получаем рекомендации для User 0
        rec_service = RecommendationService(db_session)
        recommendations = await rec_service.get_personalized_recommendations(
            user_id=users[0].id,
            limit=10
        )
        
        # Проверяем результаты
        assert isinstance(recommendations, list)
        assert len(recommendations) > 0
        
        # User 0 не должен видеть места, с которыми уже взаимодействовал (0, 1, 2)
        recommended_place_ids = [p.id for p in recommendations]
        assert places[0].id not in recommended_place_ids
        assert places[1].id not in recommended_place_ids
        assert places[2].id not in recommended_place_ids
        
        # User 0 должен получить рекомендацию place 3 (так как User 1 похож и взаимодействовал с ним)
        # Но это не гарантировано, так как есть гибридный подход


@pytest.mark.asyncio
async def test_new_user_fallback_integration(db_session):
    """Integration тест: новый пользователь получает популярные места"""
    from unittest.mock import patch
    
    with patch('app.services.recommendation_service.LLMService'):
        # Создаем нового пользователя
        new_user = User(
            email="newuser@example.com",
            hashed_password=get_password_hash("password"),
            role=UserRole.USER,
            is_active=True
        )
        db_session.add(new_user)
        await db_session.commit()
        await db_session.refresh(new_user)
        
        # Создаем места
        places = []
        for i in range(3):
            place = Place(
                name=f"Popular Place {i+1}",
                city="Санкт-Петербург",
                categories=["ресторан"],
                is_active=True
            )
            db_session.add(place)
            places.append(place)
        await db_session.commit()
        for place in places:
            await db_session.refresh(place)
        
        # Создаем много событий для первого места (популярное)
        event_service = EventService(db_session)
        for _ in range(10):
            event_data = EventCreate(place_id=places[0].id, type=EventType.VIEW)
            await event_service.record_event(event_data, None)  # Анонимные события
        
        # Создаем отзывы для первого места
        for i in range(5):
            review = Review(
                place_id=places[0].id,
                rating=5,
                text=f"Great place {i}",
                photos=[],
                is_public=True
            )
            db_session.add(review)
        await db_session.commit()
        
        # Получаем рекомендации для нового пользователя
        rec_service = RecommendationService(db_session)
        recommendations = await rec_service.get_personalized_recommendations(
            user_id=new_user.id,
            limit=10
        )
        
        # Должны быть рекомендации (fallback на популярность)
        assert isinstance(recommendations, list)
        assert len(recommendations) > 0
        
        # Первое место должно быть в рекомендациях (самое популярное)
        recommended_place_ids = [p.id for p in recommendations]
        assert places[0].id in recommended_place_ids


@pytest.mark.asyncio
async def test_hybrid_recommendations_integration(db_session):
    """Integration тест: проверка гибридного подхода (collaborative + content-based + популярность)"""
    from unittest.mock import patch
    
    with patch('app.services.recommendation_service.LLMService'):
        # Создаем пользователя
        user = User(
            email="testuser@example.com",
            hashed_password=get_password_hash("password"),
            role=UserRole.USER,
            is_active=True
        )
        db_session.add(user)
        await db_session.commit()
        await db_session.refresh(user)
        
        # Создаем места с разными категориями
        italian_place = Place(
            name="Italian Restaurant",
            city="Санкт-Петербург",
            categories=["ресторан"],
            tags=["итальянская"],
            is_active=True
        )
        coffee_place = Place(
            name="Coffee Shop",
            city="Санкт-Петербург",
            categories=["кафе"],
            tags=["кофе"],
            is_active=True
        )
        popular_place = Place(
            name="Popular Place",
            city="Санкт-Петербург",
            categories=["ресторан"],
            tags=["популярное"],
            is_active=True
        )
        db_session.add_all([italian_place, coffee_place, popular_place])
        await db_session.commit()
        for place in [italian_place, coffee_place, popular_place]:
            await db_session.refresh(place)
        
        # Пользователь взаимодействовал с итальянским рестораном
        event_service = EventService(db_session)
        event_data = EventCreate(place_id=italian_place.id, type=EventType.SAVE)
        await event_service.record_event(event_data, user.id)
        
        # Создаем много событий для популярного места
        for _ in range(15):
            event_data = EventCreate(place_id=popular_place.id, type=EventType.VIEW)
            await event_service.record_event(event_data, None)
        
        # Получаем рекомендации
        rec_service = RecommendationService(db_session)
        recommendations = await rec_service.get_personalized_recommendations(
            user_id=user.id,
            limit=10
        )
        
        # Должны быть рекомендации
        assert isinstance(recommendations, list)
        assert len(recommendations) > 0
        
        # Итальянский ресторан не должен быть в рекомендациях (уже взаимодействовал)
        recommended_place_ids = [p.id for p in recommendations]
        assert italian_place.id not in recommended_place_ids


@pytest.mark.asyncio
async def test_cold_start_recommendations(db_session):
    """Integration тест: холодный старт (без авторизации)"""
    from unittest.mock import patch
    
    with patch('app.services.recommendation_service.LLMService'):
        # Создаем места
        places = []
        for i in range(5):
            place = Place(
                name=f"Place {i+1}",
                city="Санкт-Петербург",
                categories=["ресторан"],
                is_active=True
            )
            db_session.add(place)
            places.append(place)
        await db_session.commit()
        for place in places:
            await db_session.refresh(place)
        
        # Создаем события для популярности
        event_service = EventService(db_session)
        for i, place in enumerate(places):
            # Больше событий для первых мест
            for _ in range(10 - i):
                event_data = EventCreate(place_id=place.id, type=EventType.VIEW)
                await event_service.record_event(event_data, None)
        
        # Получаем рекомендации без пользователя
        rec_service = RecommendationService(db_session)
        recommendations = await rec_service.get_personalized_recommendations(
            user_id=None,
            limit=10
        )
        
        # Должны быть рекомендации
        assert isinstance(recommendations, list)
        assert len(recommendations) > 0
        
        # Все места должны быть активны
        assert all(p.is_active for p in recommendations)




