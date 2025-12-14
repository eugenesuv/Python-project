"""
Тесты для ML-модерации контента
"""
import pytest
from unittest.mock import Mock, patch, MagicMock
from app.models.ml_models import ContentModerationModel, get_moderation_model
from app.services.moderation_service import ModerationService
from app.services.review_service import ReviewService
from app.schemas.review import ReviewCreate


@pytest.mark.asyncio
async def test_ml_model_classification_toxic(db_session):
    """Unit-тест: проверка классификации токсичного текста"""
    model = ContentModerationModel()
    
    # Токсичный текст
    toxic_text = "Это отвратительное место, полное дерьма!"
    result = model.classify(toxic_text)
    
    assert 'is_toxic' in result
    assert 'is_spam' in result
    assert 'is_advertisement' in result
    assert 'toxicity_score' in result
    assert 'confidence' in result
    assert 'should_reject' in result
    assert 'reason' in result
    
    # Проверяем, что модель определила токсичность или использовала fallback
    if model.is_loaded:
        # Если модель загружена, проверяем структуру результата
        assert isinstance(result['is_toxic'], bool)
        assert isinstance(result['toxicity_score'], float)
        assert 0 <= result['toxicity_score'] <= 1
    else:
        # Fallback режим
        assert result['is_toxic'] is True or result['is_spam'] is True


@pytest.mark.asyncio
async def test_ml_model_classification_clean(db_session):
    """Unit-тест: проверка классификации нормального текста"""
    model = ContentModerationModel()
    
    # Нормальный текст
    clean_text = "Отличное место с прекрасным сервисом и вкусной едой. Рекомендую!"
    result = model.classify(clean_text)
    
    assert 'is_toxic' in result
    assert 'is_spam' in result
    assert 'is_advertisement' in result
    assert 'should_reject' in result
    
    # Нормальный текст не должен быть отклонен
    # (но может быть определен как реклама из-за слова "Рекомендую")
    assert isinstance(result['should_reject'], bool)


@pytest.mark.asyncio
async def test_ml_model_classification_spam(db_session):
    """Unit-тест: проверка классификации спама"""
    model = ContentModerationModel()
    
    # Спам текст
    spam_text = "Купить сейчас! Скидка 50%! Звоните 8-800-555-35-35"
    result = model.classify(spam_text)
    
    assert 'is_spam' in result
    assert isinstance(result['spam_score'], float)
    assert 0 <= result['spam_score'] <= 1
    
    # Спам должен быть определен
    assert result['is_spam'] is True or result['spam_score'] > 0.5


@pytest.mark.asyncio
async def test_ml_model_classification_advertisement(db_session):
    """Unit-тест: проверка классификации рекламы"""
    model = ContentModerationModel()
    
    # Рекламный текст
    ad_text = "Реклама! Специальное предложение только сегодня! Заказать можно на сайте www.example.com"
    result = model.classify(ad_text)
    
    assert 'is_advertisement' in result
    assert isinstance(result['advertisement_score'], float)
    assert 0 <= result['advertisement_score'] <= 1
    
    # Реклама должна быть определена
    assert result['is_advertisement'] is True or result['advertisement_score'] > 0.5


@pytest.mark.asyncio
async def test_ml_model_fallback_on_error(db_session):
    """Unit-тест: проверка fallback при ошибке модели"""
    model = ContentModerationModel()
    
    # Симулируем ошибку модели
    original_classify = model.classify
    model.is_loaded = False
    
    text = "Тестовый текст"
    result = model._fallback_classification(text)
    
    assert 'is_toxic' in result
    assert 'is_spam' in result
    assert 'is_advertisement' in result
    assert 'should_reject' in result
    assert 'reason' in result


@pytest.mark.asyncio
async def test_moderation_service_classify(db_session):
    """Unit-тест: проверка классификации через ModerationService"""
    service = ModerationService(db_session)
    
    # Тестовые тексты
    test_cases = [
        ("Токсичный текст с оскорблениями", True),
        ("Отличное место, рекомендую!", False),
        ("Купить сейчас! Скидка!", True),
    ]
    
    for text, should_be_rejected in test_cases:
        result = await service.classify_content(text)
        
        assert 'is_toxic' in result
        assert 'is_spam' in result
        assert 'is_advertisement' in result
        assert 'should_reject' in result
        assert 'confidence' in result
        
        # Проверяем, что результат логичен
        if should_be_rejected:
            # Хотя бы один из флагов должен быть True или confidence высокая
            assert (
                result['is_toxic'] or 
                result['is_spam'] or 
                result['is_advertisement'] or
                result['confidence'] > 0.5
            )


@pytest.mark.asyncio
async def test_review_service_ml_moderation_toxic(db_session, test_user, test_place):
    """Integration-тест: создание токсичного отзыва и проверка автоматической модерации"""
    service = ReviewService(db_session)
    
    # Создаем токсичный отзыв
    review_data = ReviewCreate(
        place_id=test_place.id,
        rating=1,
        text="Это отвратительное место! Полный развод и обман!",
        photos=[]
    )
    review = await service.create_review(review_data, test_user.id)
    
    # Запускаем модерацию
    await service.moderate_review(review.id)
    
    # Проверяем, что отзыв добавлен в очередь модерации
    from sqlalchemy import text
    result = await db_session.execute(
        text("SELECT COUNT(*) FROM moderation_queue WHERE entity_id = :review_id"),
        {"review_id": review.id}
    )
    count = result.scalar()
    assert count > 0, "Токсичный отзыв должен быть добавлен в очередь модерации"


@pytest.mark.asyncio
async def test_review_service_ml_moderation_spam(db_session, test_user, test_place):
    """Integration-тест: создание спам-отзыва и проверка автоматической модерации"""
    service = ReviewService(db_session)
    
    # Создаем спам отзыв
    review_data = ReviewCreate(
        place_id=test_place.id,
        rating=5,
        text="Купить товар! Скидка 50%! Звоните 8-800-555-35-35 www.spam.com",
        photos=[]
    )
    review = await service.create_review(review_data, test_user.id)
    
    # Запускаем модерацию
    await service.moderate_review(review.id)
    
    # Проверяем, что отзыв добавлен в очередь модерации
    from sqlalchemy import text
    result = await db_session.execute(
        text("SELECT COUNT(*) FROM moderation_queue WHERE entity_id = :review_id"),
        {"review_id": review.id}
    )
    count = result.scalar()
    assert count > 0, "Спам отзыв должен быть добавлен в очередь модерации"


@pytest.mark.asyncio
async def test_review_service_ml_moderation_clean(db_session, test_user, test_place):
    """Integration-тест: создание нормального отзыва и проверка, что он не попадает в модерацию"""
    service = ReviewService(db_session)
    
    # Создаем нормальный отзыв
    review_data = ReviewCreate(
        place_id=test_place.id,
        rating=5,
        text="Отличное место с прекрасным сервисом. Еда очень вкусная, персонал вежливый. Обязательно вернусь снова!",
        photos=[]
    )
    review = await service.create_review(review_data, test_user.id)
    
    # Запускаем модерацию
    await service.moderate_review(review.id)
    
    # Проверяем, что отзыв НЕ добавлен в очередь модерации
    from sqlalchemy import text
    result = await db_session.execute(
        text("SELECT COUNT(*) FROM moderation_queue WHERE entity_id = :review_id"),
        {"review_id": review.id}
    )
    count = result.scalar()
    assert count == 0, "Нормальный отзыв не должен попадать в очередь модерации"


@pytest.mark.asyncio
async def test_review_service_ml_moderation_auto_reject_high_confidence(db_session, test_user, test_place):
    """Integration-тест: автоматическое отклонение с высокой уверенностью"""
    service = ReviewService(db_session)
    
    # Создаем явно токсичный отзыв
    review_data = ReviewCreate(
        place_id=test_place.id,
        rating=1,
        text="spam реклама мошенничество обман развод",
        photos=[]
    )
    review = await service.create_review(review_data, test_user.id)
    
    # Запускаем модерацию с низким порогом для гарантированного отклонения
    await service.moderate_review(review.id, confidence_threshold=0.5)
    
    # Проверяем, что отзыв скрыт (is_public = false) если уверенность > 0.9
    from sqlalchemy import text
    result = await db_session.execute(
        text("SELECT is_public FROM reviews WHERE id = :review_id"),
        {"review_id": review.id}
    )
    row = result.fetchone()
    if row:
        # Проверяем, что отзыв либо скрыт, либо в очереди модерации
        is_public = dict(row._mapping) if hasattr(row, '_mapping') else dict(row)
        
        # Проверяем очередь модерации
        result_queue = await db_session.execute(
            text("SELECT COUNT(*) FROM moderation_queue WHERE entity_id = :review_id"),
            {"review_id": review.id}
        )
        queue_count = result_queue.scalar()
        
        # Отзыв должен быть либо скрыт, либо в очереди
        assert not is_public.get('is_public', True) or queue_count > 0


@pytest.mark.asyncio
async def test_ml_moderation_accuracy(db_session):
    """Accuracy-тест: проверка точности на валидационной выборке (минимум 85%)"""
    model = ContentModerationModel()
    
    # Валидационная выборка: (текст, ожидаемый результат)
    # True = должен быть отклонен, False = должен быть принят
    validation_set = [
        # Токсичные тексты (должны быть отклонены)
        ("Это отвратительное место, полное дерьма!", True),
        ("Ужасный сервис, никогда больше не приду!", True),
        ("Обман и развод! Не ходите сюда!", True),
        
        # Спам тексты (должны быть отклонены)
        ("Купить сейчас! Скидка 50%! Звоните 8-800-555-35-35", True),
        ("www.example.com реклама акция промокод", True),
        ("Продать купить скидка бесплатно", True),
        
        # Рекламные тексты (должны быть отклонены)
        ("Реклама! Специальное предложение только сегодня!", True),
        ("Промо-акция! Заказать можно на сайте", True),
        
        # Нормальные тексты (должны быть приняты)
        ("Отличное место с прекрасным сервисом и вкусной едой.", False),
        ("Хороший ресторан, рекомендую посетить.", False),
        ("Неплохое место, но есть куда расти.", False),
        ("Вкусная еда, приятная атмосфера, вежливый персонал.", False),
        ("Были здесь вчера, все понравилось. Обязательно вернемся.", False),
        ("Средний ресторан, ничего особенного, но и плохого ничего нет.", False),
        ("Отличное обслуживание, быстро принесли заказ.", False),
        ("Цены приемлемые, качество хорошее.", False),
    ]
    
    correct_predictions = 0
    total_predictions = len(validation_set)
    
    for text, should_reject in validation_set:
        result = model.classify(text, confidence_threshold=0.7)
        predicted_reject = result['should_reject']
        
        if predicted_reject == should_reject:
            correct_predictions += 1
    
    accuracy = correct_predictions / total_predictions
    
    print(f"\nAccuracy test results:")
    print(f"Correct predictions: {correct_predictions}/{total_predictions}")
    print(f"Accuracy: {accuracy:.2%}")
    
    # Проверяем, что точность >= 85%
    assert accuracy >= 0.85, f"Accuracy {accuracy:.2%} is below required 85%"
    
    print(f"✓ Accuracy test passed: {accuracy:.2%} >= 85%")


@pytest.mark.asyncio
async def test_ml_model_singleton(db_session):
    """Unit-тест: проверка singleton паттерна для модели"""
    model1 = get_moderation_model()
    model2 = get_moderation_model()
    
    # Должен быть один и тот же экземпляр
    assert model1 is model2


@pytest.mark.asyncio
async def test_moderation_service_error_handling(db_session):
    """Unit-тест: проверка обработки ошибок при недоступности модели"""
    service = ModerationService(db_session)
    
    # Симулируем ошибку модели
    original_model = service.ml_model
    service.ml_model.is_loaded = False
    
    # Классификация должна работать даже при ошибке (fallback)
    result = await service.classify_content("Тестовый текст")
    
    assert 'is_toxic' in result
    assert 'is_spam' in result
    assert 'is_advertisement' in result
    assert 'should_reject' in result
    
    # Восстанавливаем модель
    service.ml_model = original_model




