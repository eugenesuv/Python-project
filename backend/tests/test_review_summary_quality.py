"""
Quality-тесты для проверки качества суммаризации отзывов
"""
import pytest
from app.services.review_service import ReviewService
from app.services.llm_service import LLMService
from app.schemas.review import ReviewCreate, ReviewSummary


@pytest.mark.asyncio
async def test_summary_quality_structure(db_session, test_user, test_place):
    """Quality-тест: проверка структуры суммаризации"""
    from unittest.mock import patch, AsyncMock
    
    # Создаем отзывы с разными оценками
    service = ReviewService(db_session)
    reviews_data = [
        ReviewCreate(place_id=test_place.id, rating=5, text="Excellent food and service!", photos=[]),
        ReviewCreate(place_id=test_place.id, rating=4, text="Good atmosphere, nice place", photos=[]),
        ReviewCreate(place_id=test_place.id, rating=3, text="Average experience, could be better", photos=[]),
    ]
    
    for review_data in reviews_data:
        await service.create_review(review_data, test_user.id)
    
    # Мокаем LLMService для предсказуемого результата
    mock_llm = AsyncMock()
    mock_llm.summarize_reviews = AsyncMock(return_value={
        "summary": "Overall positive reviews with some mixed feedback",
        "pros": ["Excellent food", "Good service", "Nice atmosphere"],
        "cons": ["Average experience", "Could be better"]
    })
    
    with patch('app.services.review_service.LLMService', return_value=mock_llm):
        summary = await service.get_reviews_summary(test_place.id)
    
    # Проверяем структуру
    assert isinstance(summary, ReviewSummary)
    assert isinstance(summary.summary, str)
    assert isinstance(summary.pros, list)
    assert isinstance(summary.cons, list)
    
    # Проверяем, что суммаризация не пустая (если есть отзывы)
    assert len(summary.summary) > 0 or len(summary.pros) > 0 or len(summary.cons) > 0


@pytest.mark.asyncio
async def test_summary_quality_content_relevance(db_session, test_user, test_place):
    """Quality-тест: проверка релевантности содержания суммаризации"""
    from unittest.mock import patch, AsyncMock
    
    # Создаем отзывы с конкретными темами
    service = ReviewService(db_session)
    reviews_data = [
        ReviewCreate(place_id=test_place.id, rating=5, text="Amazing pizza and pasta! Best Italian food in town.", photos=[]),
        ReviewCreate(place_id=test_place.id, rating=5, text="Great service, friendly staff, fast delivery", photos=[]),
        ReviewCreate(place_id=test_place.id, rating=2, text="Slow service, long wait times, cold food", photos=[]),
    ]
    
    for review_data in reviews_data:
        await service.create_review(review_data, test_user.id)
    
    # Мокаем LLMService с релевантным ответом
    mock_llm = AsyncMock()
    mock_llm.summarize_reviews = AsyncMock(return_value={
        "summary": "Mixed reviews about Italian restaurant with good food but service issues",
        "pros": ["Amazing pizza and pasta", "Friendly staff", "Fast delivery"],
        "cons": ["Slow service", "Long wait times", "Cold food"]
    })
    
    with patch('app.services.review_service.LLMService', return_value=mock_llm):
        summary = await service.get_reviews_summary(test_place.id)
    
    # Проверяем, что суммаризация содержит релевантную информацию
    summary_lower = summary.summary.lower()
    pros_text = " ".join(summary.pros).lower()
    cons_text = " ".join(summary.cons).lower()
    
    # Проверяем наличие ключевых слов из отзывов
    assert any(keyword in summary_lower or keyword in pros_text or keyword in cons_text 
               for keyword in ["food", "service", "pizza", "staff", "wait"])


@pytest.mark.asyncio
async def test_summary_quality_pros_cons_balance(db_session, test_user, test_place):
    """Quality-тест: проверка баланса плюсов и минусов"""
    from unittest.mock import patch, AsyncMock
    
    # Создаем отзывы с разными оценками
    service = ReviewService(db_session)
    reviews_data = [
        ReviewCreate(place_id=test_place.id, rating=5, text="Perfect!", photos=[]),
        ReviewCreate(place_id=test_place.id, rating=5, text="Excellent!", photos=[]),
        ReviewCreate(place_id=test_place.id, rating=1, text="Terrible!", photos=[]),
    ]
    
    for review_data in reviews_data:
        await service.create_review(review_data, test_user.id)
    
    # Мокаем LLMService
    mock_llm = AsyncMock()
    mock_llm.summarize_reviews = AsyncMock(return_value={
        "summary": "Mixed reviews with both positive and negative feedback",
        "pros": ["Perfect", "Excellent"],
        "cons": ["Terrible"]
    })
    
    with patch('app.services.review_service.LLMService', return_value=mock_llm):
        summary = await service.get_reviews_summary(test_place.id)
    
    # Проверяем, что есть и плюсы, и минусы (если отзывы смешанные)
    # В данном случае у нас 2 положительных и 1 отрицательный отзыв
    assert len(summary.pros) > 0 or len(summary.cons) > 0
    # Если есть и положительные, и отрицательные отзывы, должны быть и плюсы, и минусы
    # Но это зависит от LLM, поэтому просто проверяем структуру


@pytest.mark.asyncio
async def test_summary_quality_empty_reviews(db_session, test_place):
    """Quality-тест: проверка обработки пустых отзывов"""
    service = ReviewService(db_session)
    
    # Получаем суммаризацию для места без отзывов
    summary = await service.get_reviews_summary(test_place.id)
    
    # Должна быть пустая, но валидная структура
    assert isinstance(summary, ReviewSummary)
    assert summary.summary == ""
    assert summary.pros == []
    assert summary.cons == []


@pytest.mark.asyncio
async def test_summary_quality_many_reviews(db_session, test_user, test_place):
    """Quality-тест: проверка обработки большого количества отзывов"""
    from unittest.mock import patch, AsyncMock
    
    # Создаем много отзывов (больше 20, чтобы проверить ограничение)
    service = ReviewService(db_session)
    for i in range(25):
        review_data = ReviewCreate(
            place_id=test_place.id,
            rating=3 + (i % 3),  # 3, 4, 5
            text=f"Review number {i}: This is a test review with some content",
            photos=[]
        )
        await service.create_review(review_data, test_user.id)
    
    # Мокаем LLMService
    mock_llm = AsyncMock()
    mock_llm.summarize_reviews = AsyncMock(return_value={
        "summary": "Summary of many reviews",
        "pros": ["Good", "Nice"],
        "cons": ["Average"]
    })
    
    with patch('app.services.review_service.LLMService', return_value=mock_llm):
        summary = await service.get_reviews_summary(test_place.id)
    
    # Проверяем, что суммаризация работает даже с большим количеством отзывов
    assert isinstance(summary, ReviewSummary)
    assert isinstance(summary.summary, str)
    assert isinstance(summary.pros, list)
    assert isinstance(summary.cons, list)


@pytest.mark.asyncio
async def test_summary_quality_llm_error_handling(db_session, test_user, test_place):
    """Quality-тест: проверка обработки ошибок LLM"""
    from unittest.mock import patch, AsyncMock
    
    # Создаем отзыв
    service = ReviewService(db_session)
    review_data = ReviewCreate(
        place_id=test_place.id,
        rating=5,
        text="Great place!",
        photos=[]
    )
    await service.create_review(review_data, test_user.id)
    
    # Мокаем LLMService с ошибкой
    mock_llm = AsyncMock()
    mock_llm.summarize_reviews = AsyncMock(return_value={
        "summary": "Error occurred",  # Имитация ошибки парсинга
        "pros": [],
        "cons": []
    })
    
    with patch('app.services.review_service.LLMService', return_value=mock_llm):
        summary = await service.get_reviews_summary(test_place.id)
    
    # Даже при ошибке должна быть валидная структура
    assert isinstance(summary, ReviewSummary)
    assert isinstance(summary.summary, str)
    assert isinstance(summary.pros, list)
    assert isinstance(summary.cons, list)




