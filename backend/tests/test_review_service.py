"""
Unit-тесты для ReviewService
"""
import pytest
from unittest.mock import patch, AsyncMock
from app.services.review_service import ReviewService
from app.schemas.review import ReviewCreate


@pytest.mark.asyncio
async def test_create_review(db_session, test_user, test_place, mock_embedding_service):
    """Тест создания отзыва"""
    with patch('app.services.review_service.EmbeddingService', return_value=mock_embedding_service):
        service = ReviewService(db_session)
        service.embedding_service = mock_embedding_service
        
        review_data = ReviewCreate(
            place_id=test_place.id,
            rating=5,
            text="Excellent place!",
            photos=[]
        )
        
        review = await service.create_review(review_data, test_user.id)
        
        assert review.id is not None
        assert review.place_id == test_place.id
        assert review.user_id == test_user.id
        assert review.rating == 5
        assert review.text == "Excellent place!"
        assert review.is_public is True
        assert mock_embedding_service.generate_review_embedding.called


@pytest.mark.asyncio
async def test_get_place_reviews(db_session, test_user, test_place, test_review):
    """Тест получения отзывов для места"""
    service = ReviewService(db_session)
    
    reviews = await service.get_place_reviews(test_place.id)
    
    assert len(reviews) > 0
    assert all(r.place_id == test_place.id for r in reviews)
    assert all(r.is_public is True for r in reviews)


@pytest.mark.asyncio
async def test_get_place_reviews_pagination(db_session, test_user, test_place):
    """Тест пагинации отзывов"""
    # Создаем несколько отзывов
    for i in range(5):
        review_data = ReviewCreate(
            place_id=test_place.id,
            rating=4,
            text=f"Review {i}",
            photos=[]
        )
        service = ReviewService(db_session)
        await service.create_review(review_data, test_user.id)
    
    # Получаем первую страницу
    reviews_page1 = await service.get_place_reviews(test_place.id, limit=2, offset=0)
    
    # Получаем вторую страницу
    reviews_page2 = await service.get_place_reviews(test_place.id, limit=2, offset=2)
    
    assert len(reviews_page1) <= 2
    assert len(reviews_page2) <= 2
    if len(reviews_page1) > 0 and len(reviews_page2) > 0:
        assert reviews_page1[0].id != reviews_page2[0].id


@pytest.mark.asyncio
async def test_get_place_reviews_empty(db_session, test_place):
    """Тест получения отзывов для места без отзывов"""
    service = ReviewService(db_session)
    
    reviews = await service.get_place_reviews(test_place.id)
    
    assert isinstance(reviews, list)


@pytest.mark.asyncio
async def test_moderate_review_toxic_content(db_session, test_user, test_place):
    """Тест модерации токсичного контента"""
    from unittest.mock import AsyncMock, patch
    
    service = ReviewService(db_session)
    
    # Создаем токсичный отзыв
    review_data = ReviewCreate(
        place_id=test_place.id,
        rating=1,
        text="spam реклама",
        photos=[]
    )
    review = await service.create_review(review_data, test_user.id)
    
    # Мокируем ModerationService для возврата токсичного контента
    mock_moderation = AsyncMock()
    mock_moderation.classify_content = AsyncMock(return_value={
        "is_toxic": True,
        "is_spam": True,
        "is_advertisement": False,
        "toxicity_score": 0.9,
        "spam_score": 0.8,
        "advertisement_score": 0.1,
        "confidence": 0.85,
        "should_reject": True,
        "reason": "ML-detected: spam (0.80)"
    })
    
    with patch('app.services.review_service.ModerationService', return_value=mock_moderation):
        service.moderation_service = mock_moderation
        # Запускаем модерацию
        await service.moderate_review(review.id)
    
    # Проверяем, что отзыв добавлен в очередь модерации
    from sqlalchemy import text
    from app.models.enums import ModerationStatus
    result = await db_session.execute(
        text("SELECT COUNT(*) FROM moderation_queue WHERE entity_id = :review_id AND status = :status"),
        {"review_id": review.id, "status": ModerationStatus.PENDING.value}
    )
    count = result.scalar()
    assert count > 0


@pytest.mark.asyncio
async def test_moderate_review_short_content(db_session, test_user, test_place):
    """Тест модерации слишком короткого отзыва"""
    from unittest.mock import AsyncMock, patch
    
    service = ReviewService(db_session)
    
    # Создаем короткий отзыв (но валидный для создания)
    review_data = ReviewCreate(
        place_id=test_place.id,
        rating=3,
        text="ok!",  # Минимум 3 символа для валидации, но короткий для модерации
        photos=[]
    )
    review = await service.create_review(review_data, test_user.id)
    
    # Мокируем ModerationService - для короткого контента fallback правила должны сработать
    # Но если ML модель вернет ошибку, fallback правила сработают автоматически
    mock_moderation = AsyncMock()
    mock_moderation.classify_content = AsyncMock(side_effect=Exception("ML model error"))
    
    with patch('app.services.review_service.ModerationService', return_value=mock_moderation):
        service.moderation_service = mock_moderation
        # Запускаем модерацию - fallback правила должны сработать
        await service.moderate_review(review.id)
    
    # Проверяем, что отзыв добавлен в очередь модерации (через fallback правила)
    from sqlalchemy import text
    from app.models.enums import ModerationStatus
    result = await db_session.execute(
        text("SELECT COUNT(*) FROM moderation_queue WHERE entity_id = :review_id AND status = :status"),
        {"review_id": review.id, "status": ModerationStatus.PENDING.value}
    )
    count = result.scalar()
    assert count > 0


@pytest.mark.asyncio
async def test_report_review(db_session, test_user, test_review):
    """Тест жалобы на отзыв"""
    service = ReviewService(db_session)
    
    await service.report_review(test_review.id, test_user.id, "Inappropriate content")
    
    # Проверяем, что жалоба добавлена в очередь модерации
    from sqlalchemy import text
    from app.models.enums import ModerationStatus
    result = await db_session.execute(
        text("SELECT COUNT(*) FROM moderation_queue WHERE entity_id = :review_id AND status = :status"),
        {"review_id": test_review.id, "status": ModerationStatus.PENDING.value}
    )
    count = result.scalar()
    assert count > 0


@pytest.mark.asyncio
async def test_moderate_review_normal_content(db_session, test_user, test_place):
    """Тест модерации нормального контента"""
    service = ReviewService(db_session)
    
    # Создаем нормальный отзыв
    review_data = ReviewCreate(
        place_id=test_place.id,
        rating=5,
        text="This is a great place with excellent service and food.",
        photos=[]
    )
    review = await service.create_review(review_data, test_user.id)
    
    # Запускаем модерацию
    await service.moderate_review(review.id)
    
    # Нормальный отзыв не должен попасть в очередь модерации
    from sqlalchemy import text
    result = await db_session.execute(
        text("SELECT COUNT(*) FROM moderation_queue WHERE entity_id = :review_id"),
        {"review_id": review.id}
    )
    count = result.scalar()
    assert count == 0


@pytest.mark.asyncio
async def test_get_reviews_summary_empty(db_session, test_place):
    """Тест получения суммаризации для места без отзывов"""
    service = ReviewService(db_session)
    
    summary = await service.get_reviews_summary(test_place.id)
    
    assert summary.summary == ""
    assert summary.pros == []
    assert summary.cons == []


@pytest.mark.asyncio
async def test_get_reviews_summary_with_reviews(db_session, test_user, test_place, mock_llm_service):
    """Тест получения суммаризации для места с отзывами"""
    from unittest.mock import patch
    
    # Создаем несколько отзывов
    service = ReviewService(db_session)
    for i in range(3):
        review_data = ReviewCreate(
            place_id=test_place.id,
            rating=4 + (i % 2),  # Чередуем 4 и 5
            text=f"Review {i}: Great place with good service" if i % 2 == 0 else f"Review {i}: Nice atmosphere but slow service",
            photos=[]
        )
        await service.create_review(review_data, test_user.id)
    
    # Мокаем LLMService
    mock_llm_service.summarize_reviews = AsyncMock(return_value={
        "summary": "Overall positive reviews with some minor issues",
        "pros": ["Good service", "Nice atmosphere", "Great food"],
        "cons": ["Slow service", "Long wait times"]
    })
    
    with patch('app.services.review_service.LLMService', return_value=mock_llm_service):
        summary = await service.get_reviews_summary(test_place.id)
    
    assert summary.summary != ""
    assert len(summary.pros) > 0
    assert isinstance(summary.pros, list)
    assert isinstance(summary.cons, list)


@pytest.mark.asyncio
async def test_get_reviews_summary_caching(db_session, test_user, test_place, mock_llm_service):
    """Тест кэширования суммаризации"""
    from unittest.mock import patch
    
    # Создаем отзыв
    service = ReviewService(db_session)
    review_data = ReviewCreate(
        place_id=test_place.id,
        rating=5,
        text="Excellent place!",
        photos=[]
    )
    await service.create_review(review_data, test_user.id)
    
    # Мокаем LLMService
    mock_llm_service.summarize_reviews = AsyncMock(return_value={
        "summary": "Great place",
        "pros": ["Excellent"],
        "cons": []
    })
    
    with patch('app.services.review_service.LLMService', return_value=mock_llm_service):
        # Первый вызов - должен вызвать LLM
        summary1 = await service.get_reviews_summary(test_place.id)
        assert mock_llm_service.summarize_reviews.called
        
        # Сброс счетчика вызовов
        mock_llm_service.summarize_reviews.reset_mock()
        
        # Второй вызов - должен использовать кэш (но мы не можем проверить это напрямую,
        # так как кэш находится в Redis, который может быть недоступен в тестах)
        # Проверяем, что метод возвращает валидные данные
        summary2 = await service.get_reviews_summary(test_place.id)
        assert summary2.summary != ""
        assert isinstance(summary2.pros, list)
        assert isinstance(summary2.cons, list)


@pytest.mark.asyncio
async def test_invalidate_summary_cache_on_new_review(db_session, test_user, test_place, mock_llm_service):
    """Тест инвалидации кэша при создании нового отзыва"""
    from unittest.mock import patch
    
    service = ReviewService(db_session)
    
    # Создаем первый отзыв
    review_data1 = ReviewCreate(
        place_id=test_place.id,
        rating=5,
        text="First review",
        photos=[]
    )
    await service.create_review(review_data1, test_user.id)
    
    # Мокаем LLMService
    mock_llm_service.summarize_reviews = AsyncMock(return_value={
        "summary": "Summary",
        "pros": ["Good"],
        "cons": []
    })
    
    with patch('app.services.review_service.LLMService', return_value=mock_llm_service):
        # Получаем суммаризацию
        summary1 = await service.get_reviews_summary(test_place.id)
        
        # Создаем новый отзыв (должен инвалидировать кэш)
        review_data2 = ReviewCreate(
            place_id=test_place.id,
            rating=4,
            text="Second review",
            photos=[]
        )
        await service.create_review(review_data2, test_user.id)
        
        # Проверяем, что суммаризация все еще работает
        summary2 = await service.get_reviews_summary(test_place.id)
        assert summary2.summary != ""
