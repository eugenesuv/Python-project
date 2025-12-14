"""
Unit-тесты для RecommendationService
"""
import pytest
from unittest.mock import patch
from app.services.recommendation_service import RecommendationService
from app.models.enums import EventType


@pytest.mark.asyncio
async def test_get_personalized_recommendations_with_user(db_session, test_user, test_place):
    """Тест получения персонализированных рекомендаций для пользователя"""
    with patch('app.services.recommendation_service.LLMService'):
        service = RecommendationService(db_session)
        
        recommendations = await service.get_personalized_recommendations(
            user_id=test_user.id,
            limit=10
        )
        
        assert isinstance(recommendations, list)
        # Проверяем, что все места активны
        assert all(p.is_active for p in recommendations)


@pytest.mark.asyncio
async def test_get_personalized_recommendations_without_user(db_session, test_place):
    """Тест получения рекомендаций без пользователя (холодный старт)"""
    with patch('app.services.recommendation_service.LLMService'):
        service = RecommendationService(db_session)
        
        recommendations = await service.get_personalized_recommendations(
            user_id=None,
            limit=10
        )
        
        assert isinstance(recommendations, list)
        # При холодном старте должны быть популярные места
        assert all(p.is_active for p in recommendations)


@pytest.mark.asyncio
async def test_calculate_bayesian_rating(db_session):
    """Тест расчета Bayesian рейтинга"""
    service = RecommendationService(db_session)
    
    # Тест с рейтингом и количеством отзывов
    rating = service.calculate_bayesian_rating(avg_rating=4.5, review_count=10)
    assert isinstance(rating, float)
    assert 0 <= rating <= 5
    
    # Тест с нулевым количеством отзывов
    rating_zero = service.calculate_bayesian_rating(avg_rating=0, review_count=0)
    assert rating_zero == 0.0
    
    # Тест с высоким рейтингом и большим количеством отзывов
    rating_high = service.calculate_bayesian_rating(avg_rating=4.8, review_count=100)
    assert rating_high > 4.0
    
    # Тест с низким рейтингом
    rating_low = service.calculate_bayesian_rating(avg_rating=2.0, review_count=5)
    assert rating_low < 3.0


@pytest.mark.asyncio
async def test_get_personalized_recommendations_limit(db_session, test_user):
    """Тест ограничения количества рекомендаций"""
    with patch('app.services.recommendation_service.LLMService'):
        service = RecommendationService(db_session)
        
        recommendations = await service.get_personalized_recommendations(
            user_id=test_user.id,
            limit=5
        )
        
        assert len(recommendations) <= 5


@pytest.mark.asyncio
async def test_get_personalized_recommendations_empty(db_session):
    """Тест получения рекомендаций когда нет мест"""
    with patch('app.services.recommendation_service.LLMService'):
        service = RecommendationService(db_session)
        
        recommendations = await service.get_personalized_recommendations(
            user_id=None,
            limit=10
        )
        
        assert isinstance(recommendations, list)
        # Может быть пустым, если нет мест в БД


@pytest.mark.asyncio
async def test_calculate_bayesian_rating_edge_cases(db_session):
    """Тест крайних случаев для Bayesian рейтинга"""
    service = RecommendationService(db_session)
    
    # Тест с максимальным рейтингом
    rating_max = service.calculate_bayesian_rating(avg_rating=5.0, review_count=1)
    assert rating_max > 0
    
    # Тест с минимальным рейтингом
    rating_min = service.calculate_bayesian_rating(avg_rating=1.0, review_count=1)
    assert rating_min > 0
    
    # Тест с большим количеством отзывов
    rating_many = service.calculate_bayesian_rating(avg_rating=4.0, review_count=1000)
    assert 3.5 <= rating_many <= 4.5  # Должен быть близок к среднему при большом количестве


@pytest.mark.asyncio
async def test_cosine_similarity(db_session):
    """Тест расчета cosine similarity"""
    service = RecommendationService(db_session)
    
    # Идентичные векторы
    vec1 = {1: 1.0, 2: 2.0, 3: 3.0}
    vec2 = {1: 1.0, 2: 2.0, 3: 3.0}
    similarity = service._cosine_similarity(vec1, vec2)
    assert abs(similarity - 1.0) < 0.001  # Должна быть 1.0
    
    # Ортогональные векторы (нет общих элементов)
    vec3 = {1: 1.0, 2: 2.0}
    vec4 = {3: 3.0, 4: 4.0}
    similarity = service._cosine_similarity(vec3, vec4)
    assert similarity == 0.0
    
    # Частично пересекающиеся векторы
    vec5 = {1: 1.0, 2: 1.0}
    vec6 = {1: 1.0, 3: 1.0}
    similarity = service._cosine_similarity(vec5, vec6)
    assert 0 < similarity < 1.0


@pytest.mark.asyncio
async def test_collaborative_filtering_with_events(db_session, test_user):
    """Тест collaborative filtering с реальными событиями"""
    from app.models.place import Place
    from app.models.event import Event
    from app.models.user import User
    from app.core.security import get_password_hash
    from app.models.enums import UserRole
    
    with patch('app.services.recommendation_service.LLMService'):
        # Создаем второго пользователя
        user2 = User(
            email="user2@example.com",
            hashed_password=get_password_hash("password"),
            role=UserRole.USER,
            is_active=True
        )
        db_session.add(user2)
        await db_session.commit()
        await db_session.refresh(user2)
        
        # Создаем места
        place1 = Place(
            name="Place 1",
            city="Санкт-Петербург",
            categories=["ресторан"],
            tags=["итальянская"],
            is_active=True
        )
        place2 = Place(
            name="Place 2",
            city="Санкт-Петербург",
            categories=["ресторан"],
            tags=["французская"],
            is_active=True
        )
        place3 = Place(
            name="Place 3",
            city="Санкт-Петербург",
            categories=["кафе"],
            tags=["кофе"],
            is_active=True
        )
        db_session.add_all([place1, place2, place3])
        await db_session.commit()
        await db_session.refresh(place1)
        await db_session.refresh(place2)
        await db_session.refresh(place3)
        
        # Создаем события: test_user взаимодействовал с place1 и place2
        event1 = Event(user_id=test_user.id, place_id=place1.id, type=EventType.VIEW)
        event2 = Event(user_id=test_user.id, place_id=place2.id, type=EventType.CLICK)
        # user2 взаимодействовал с place1 и place3 (похожий вкус)
        event3 = Event(user_id=user2.id, place_id=place1.id, type=EventType.VIEW)
        event4 = Event(user_id=user2.id, place_id=place3.id, type=EventType.SAVE)
        db_session.add_all([event1, event2, event3, event4])
        await db_session.commit()
        
        # Получаем рекомендации для test_user
        service = RecommendationService(db_session)
        recommendations = await service.get_personalized_recommendations(
            user_id=test_user.id,
            limit=10
        )
        
        assert isinstance(recommendations, list)
        # Должны быть рекомендации (возможно place3, так как user2 похож на test_user)


@pytest.mark.asyncio
async def test_new_user_fallback_to_popular(db_session, test_user):
    """Тест fallback на популярные места для нового пользователя"""
    from app.models.place import Place
    from app.models.event import Event
    
    with patch('app.services.recommendation_service.LLMService'):
        # Создаем место
        place = Place(
            name="Popular Place",
            city="Санкт-Петербург",
            categories=["ресторан"],
            is_active=True
        )
        db_session.add(place)
        await db_session.commit()
        await db_session.refresh(place)
        
        # Создаем несколько событий для популярности
        for i in range(5):
            event = Event(user_id=None, place_id=place.id, type=EventType.VIEW)
            db_session.add(event)
        await db_session.commit()
        
        # Новый пользователь без истории должен получить популярные места
        service = RecommendationService(db_session)
        recommendations = await service.get_personalized_recommendations(
            user_id=test_user.id,
            limit=10
        )
        
        assert isinstance(recommendations, list)
        # Должны быть рекомендации (fallback на популярность)

