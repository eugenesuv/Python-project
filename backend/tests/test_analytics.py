"""
Тесты для AnalyticsService и API эндпоинтов аналитики
"""
import pytest
from datetime import datetime, timedelta
from app.services.analytics_service import AnalyticsService
from app.models.event import Event
from app.models.place import Place
from app.models.user import User
from app.models.enums import EventType, UserRole
from app.core.security import get_password_hash


# ==================== Unit-тесты ====================

@pytest.mark.asyncio
async def test_get_popular_places_by_views(db_session, test_place):
    """Unit-тест: проверка получения популярных мест по просмотрам"""
    service = AnalyticsService(db_session)
    
    # Создаем еще одно место
    place2 = Place(
        name="Place 2",
        city="Санкт-Петербург",
        categories=["кафе"],
        is_active=True
    )
    db_session.add(place2)
    await db_session.commit()
    await db_session.refresh(place2)
    
    # Создаем события: place1 - 5 просмотров, place2 - 3 просмотра
    events = [
        Event(place_id=test_place.id, type=EventType.VIEW),
        Event(place_id=test_place.id, type=EventType.VIEW),
        Event(place_id=test_place.id, type=EventType.VIEW),
        Event(place_id=test_place.id, type=EventType.VIEW),
        Event(place_id=test_place.id, type=EventType.VIEW),
        Event(place_id=place2.id, type=EventType.VIEW),
        Event(place_id=place2.id, type=EventType.VIEW),
        Event(place_id=place2.id, type=EventType.VIEW),
    ]
    db_session.add_all(events)
    await db_session.commit()
    
    # Получаем популярные места
    popular = await service.get_popular_places(event_type=EventType.VIEW, limit=10)
    
    assert len(popular) == 2
    assert popular[0]['place_id'] == test_place.id
    assert popular[0]['views'] == 5
    assert popular[1]['place_id'] == place2.id
    assert popular[1]['views'] == 3


@pytest.mark.asyncio
async def test_get_popular_places_by_clicks(db_session, test_place):
    """Unit-тест: проверка получения популярных мест по кликам"""
    service = AnalyticsService(db_session)
    
    # Создаем еще одно место
    place2 = Place(
        name="Place 2",
        city="Санкт-Петербург",
        categories=["кафе"],
        is_active=True
    )
    db_session.add(place2)
    await db_session.commit()
    await db_session.refresh(place2)
    
    # Создаем события: place1 - 3 клика, place2 - 1 клик
    events = [
        Event(place_id=test_place.id, type=EventType.CLICK),
        Event(place_id=test_place.id, type=EventType.CLICK),
        Event(place_id=test_place.id, type=EventType.CLICK),
        Event(place_id=place2.id, type=EventType.CLICK),
    ]
    db_session.add_all(events)
    await db_session.commit()
    
    # Получаем популярные места
    popular = await service.get_popular_places(event_type=EventType.CLICK, limit=10)
    
    assert len(popular) == 2
    assert popular[0]['place_id'] == test_place.id
    assert popular[0]['clicks'] == 3
    assert popular[1]['place_id'] == place2.id
    assert popular[1]['clicks'] == 1


@pytest.mark.asyncio
async def test_get_trends_growth(db_session, test_place):
    """Unit-тест: проверка расчета трендов роста популярности"""
    service = AnalyticsService(db_session)
    
    now = datetime.utcnow()
    
    # Создаем события в предыдущем периоде (8-14 дней назад)
    old_events = [
        Event(
            place_id=test_place.id,
            type=EventType.VIEW,
            ts=now - timedelta(days=10)
        ),
        Event(
            place_id=test_place.id,
            type=EventType.VIEW,
            ts=now - timedelta(days=12)
        ),
    ]
    
    # Создаем события в текущем периоде (последние 7 дней)
    new_events = [
        Event(
            place_id=test_place.id,
            type=EventType.VIEW,
            ts=now - timedelta(days=2)
        ),
        Event(
            place_id=test_place.id,
            type=EventType.VIEW,
            ts=now - timedelta(days=3)
        ),
        Event(
            place_id=test_place.id,
            type=EventType.VIEW,
            ts=now - timedelta(days=4)
        ),
        Event(
            place_id=test_place.id,
            type=EventType.VIEW,
            ts=now - timedelta(days=5)
        ),
    ]
    
    db_session.add_all(old_events + new_events)
    await db_session.commit()
    
    # Получаем тренды
    trends = await service.get_trends(place_id=test_place.id, days=7)
    
    assert len(trends) == 1
    assert trends[0]['place_id'] == test_place.id
    assert trends[0]['current_period_count'] == 4
    assert trends[0]['previous_period_count'] == 2
    assert trends[0]['growth_absolute'] == 2
    # Рост должен быть 100% (4 - 2) / 2 * 100
    assert trends[0]['growth_rate'] == 100.0


@pytest.mark.asyncio
async def test_get_conversion_metrics(db_session, test_place):
    """Unit-тест: проверка расчета метрик конверсии"""
    service = AnalyticsService(db_session)
    
    # Создаем события: 10 просмотров, 5 кликов, 2 сохранения
    views = [Event(place_id=test_place.id, type=EventType.VIEW) for _ in range(10)]
    clicks = [Event(place_id=test_place.id, type=EventType.CLICK) for _ in range(5)]
    saves = [Event(place_id=test_place.id, type=EventType.SAVE) for _ in range(2)]
    
    db_session.add_all(views + clicks + saves)
    await db_session.commit()
    
    # Получаем метрики конверсии
    metrics = await service.get_conversion_metrics(place_id=test_place.id)
    
    assert metrics['views'] == 10
    assert metrics['clicks'] == 5
    assert metrics['saves'] == 2
    assert metrics['view_to_click_rate'] == 50.0  # 5/10 * 100
    assert metrics['click_to_save_rate'] == 40.0  # 2/5 * 100
    assert metrics['view_to_save_rate'] == 20.0  # 2/10 * 100


@pytest.mark.asyncio
async def test_get_user_analytics(db_session, test_user, test_place):
    """Unit-тест: проверка получения персонализированной аналитики"""
    service = AnalyticsService(db_session)
    
    # Создаем еще одно место
    place2 = Place(
        name="Place 2",
        city="Санкт-Петербург",
        categories=["кафе"],
        is_active=True
    )
    db_session.add(place2)
    await db_session.commit()
    await db_session.refresh(place2)
    
    # Создаем события для пользователя
    events = [
        Event(user_id=test_user.id, place_id=test_place.id, type=EventType.VIEW),
        Event(user_id=test_user.id, place_id=test_place.id, type=EventType.VIEW),
        Event(user_id=test_user.id, place_id=test_place.id, type=EventType.CLICK),
        Event(user_id=test_user.id, place_id=test_place.id, type=EventType.SAVE),
        Event(user_id=test_user.id, place_id=place2.id, type=EventType.VIEW),
        Event(user_id=test_user.id, place_id=place2.id, type=EventType.CLICK),
    ]
    db_session.add_all(events)
    await db_session.commit()
    
    # Получаем аналитику пользователя
    analytics = await service.get_user_analytics(user_id=test_user.id)
    
    assert analytics['user_id'] == test_user.id
    assert analytics['views'] == 3
    assert analytics['clicks'] == 2
    assert analytics['saves'] == 1
    assert analytics['places_interacted'] == 2
    assert len(analytics['top_places']) == 2
    assert analytics['top_places'][0]['place_id'] == test_place.id  # Больше событий


# ==================== Integration-тесты ====================

@pytest.mark.asyncio
async def test_integration_popular_places_with_filters(db_session):
    """Integration-тест: создание событий и проверка аналитики популярных мест"""
    service = AnalyticsService(db_session)
    
    # Создаем места
    places = []
    for i in range(3):
        place = Place(
            name=f"Place {i+1}",
            city="Санкт-Петербург",
            categories=["ресторан"],
            is_active=True
        )
        places.append(place)
    db_session.add_all(places)
    await db_session.commit()
    for place in places:
        await db_session.refresh(place)
    
    # Создаем пользователей
    users = []
    for i in range(3):
        user = User(
            email=f"user{i}@example.com",
            hashed_password=get_password_hash("password"),
            role=UserRole.USER,
            is_active=True
        )
        users.append(user)
    db_session.add_all(users)
    await db_session.commit()
    for user in users:
        await db_session.refresh(user)
    
    # Создаем события с разными датами
    now = datetime.utcnow()
    events = []
    
    # Place 0: 5 просмотров, 3 клика (все в последние 7 дней)
    for i in range(5):
        events.append(Event(
            user_id=users[i % 3].id,
            place_id=places[0].id,
            type=EventType.VIEW,
            ts=now - timedelta(days=i % 7)
        ))
    for i in range(3):
        events.append(Event(
            user_id=users[i].id,
            place_id=places[0].id,
            type=EventType.CLICK,
            ts=now - timedelta(days=i % 7)
        ))
    
    # Place 1: 3 просмотра, 1 клик
    for i in range(3):
        events.append(Event(
            user_id=users[i].id,
            place_id=places[1].id,
            type=EventType.VIEW,
            ts=now - timedelta(days=i % 7)
        ))
    events.append(Event(
        user_id=users[0].id,
        place_id=places[1].id,
        type=EventType.CLICK,
        ts=now - timedelta(days=1)
    ))
    
    # Place 2: 1 просмотр (старый, больше 7 дней назад)
    events.append(Event(
        user_id=users[0].id,
        place_id=places[2].id,
        type=EventType.VIEW,
        ts=now - timedelta(days=10)
    ))
    
    db_session.add_all(events)
    await db_session.commit()
    
    # Тестируем фильтрацию по дате
    start_date = now - timedelta(days=7)
    popular = await service.get_popular_places(
        event_type=None,
        limit=10,
        start_date=start_date
    )
    
    # Place 2 не должен попасть в результат (событие старше 7 дней)
    place_ids = [p['place_id'] for p in popular]
    assert places[2].id not in place_ids
    
    # Place 0 должен быть первым (больше всего событий)
    assert popular[0]['place_id'] == places[0].id
    assert popular[0]['total_events'] == 8  # 5 просмотров + 3 клика


@pytest.mark.asyncio
async def test_integration_trends_multiple_places(db_session):
    """Integration-тест: тренды для нескольких мест"""
    service = AnalyticsService(db_session)
    
    # Создаем места
    places = []
    for i in range(3):
        place = Place(
            name=f"Trend Place {i+1}",
            city="Санкт-Петербург",
            categories=["ресторан"],
            is_active=True
        )
        places.append(place)
    db_session.add_all(places)
    await db_session.commit()
    for place in places:
        await db_session.refresh(place)
    
    now = datetime.utcnow()
    events = []
    
    # Place 0: рост (2 -> 5)
    events.append(Event(place_id=places[0].id, type=EventType.VIEW, ts=now - timedelta(days=10)))
    events.append(Event(place_id=places[0].id, type=EventType.VIEW, ts=now - timedelta(days=12)))
    for i in range(5):
        events.append(Event(place_id=places[0].id, type=EventType.VIEW, ts=now - timedelta(days=i % 7)))
    
    # Place 1: падение (5 -> 2)
    for i in range(5):
        events.append(Event(place_id=places[1].id, type=EventType.VIEW, ts=now - timedelta(days=10 + i)))
    events.append(Event(place_id=places[1].id, type=EventType.VIEW, ts=now - timedelta(days=2)))
    events.append(Event(place_id=places[1].id, type=EventType.VIEW, ts=now - timedelta(days=3)))
    
    # Place 2: новый (0 -> 3)
    for i in range(3):
        events.append(Event(place_id=places[2].id, type=EventType.VIEW, ts=now - timedelta(days=i % 7)))
    
    db_session.add_all(events)
    await db_session.commit()
    
    # Получаем тренды
    trends = await service.get_trends(days=7, limit=10)
    
    # Проверяем, что все места есть в результатах
    place_ids = [t['place_id'] for t in trends]
    assert places[0].id in place_ids
    assert places[1].id in place_ids
    assert places[2].id in place_ids
    
    # Place 0 должен иметь положительный рост
    place0_trend = next(t for t in trends if t['place_id'] == places[0].id)
    assert place0_trend['growth_rate'] > 0
    
    # Place 2 должен иметь бесконечный рост (новый)
    place2_trend = next(t for t in trends if t['place_id'] == places[2].id)
    assert place2_trend['previous_period_count'] == 0
    assert place2_trend['current_period_count'] == 3


@pytest.mark.asyncio
async def test_integration_conversion_funnel(db_session):
    """Integration-тест: полная воронка конверсии"""
    service = AnalyticsService(db_session)
    
    # Создаем места
    places = []
    for i in range(2):
        place = Place(
            name=f"Conversion Place {i+1}",
            city="Санкт-Петербург",
            categories=["ресторан"],
            is_active=True
        )
        places.append(place)
    db_session.add_all(places)
    await db_session.commit()
    for place in places:
        await db_session.refresh(place)
    
    # Создаем события для воронки
    # Place 0: 100 просмотров -> 30 кликов -> 10 сохранений
    # Place 1: 50 просмотров -> 20 кликов -> 5 сохранений
    events = []
    
    # Place 0
    for _ in range(100):
        events.append(Event(place_id=places[0].id, type=EventType.VIEW))
    for _ in range(30):
        events.append(Event(place_id=places[0].id, type=EventType.CLICK))
    for _ in range(10):
        events.append(Event(place_id=places[0].id, type=EventType.SAVE))
    
    # Place 1
    for _ in range(50):
        events.append(Event(place_id=places[1].id, type=EventType.VIEW))
    for _ in range(20):
        events.append(Event(place_id=places[1].id, type=EventType.CLICK))
    for _ in range(5):
        events.append(Event(place_id=places[1].id, type=EventType.SAVE))
    
    db_session.add_all(events)
    await db_session.commit()
    
    # Получаем общие метрики
    all_metrics = await service.get_conversion_metrics()
    assert all_metrics['views'] == 150
    assert all_metrics['clicks'] == 50
    assert all_metrics['saves'] == 15
    assert all_metrics['view_to_click_rate'] == pytest.approx(33.33, abs=0.1)
    assert all_metrics['click_to_save_rate'] == 30.0
    assert all_metrics['view_to_save_rate'] == 10.0
    
    # Получаем метрики для Place 0
    place0_metrics = await service.get_conversion_metrics(place_id=places[0].id)
    assert place0_metrics['views'] == 100
    assert place0_metrics['clicks'] == 30
    assert place0_metrics['saves'] == 10
    assert place0_metrics['view_to_click_rate'] == 30.0
    assert place0_metrics['click_to_save_rate'] == pytest.approx(33.33, abs=0.1)


@pytest.mark.asyncio
async def test_integration_user_analytics_complete(db_session, test_user):
    """Integration-тест: полная персонализированная аналитика"""
    service = AnalyticsService(db_session)
    
    # Создаем места
    places = []
    for i in range(5):
        place = Place(
            name=f"User Place {i+1}",
            city="Санкт-Петербург",
            categories=["ресторан"],
            is_active=True
        )
        places.append(place)
    db_session.add_all(places)
    await db_session.commit()
    for place in places:
        await db_session.refresh(place)
    
    # Создаем события для пользователя
    # Place 0: много взаимодействий (топ)
    events = [
        Event(user_id=test_user.id, place_id=places[0].id, type=EventType.VIEW),
        Event(user_id=test_user.id, place_id=places[0].id, type=EventType.VIEW),
        Event(user_id=test_user.id, place_id=places[0].id, type=EventType.CLICK),
        Event(user_id=test_user.id, place_id=places[0].id, type=EventType.SAVE),
        Event(user_id=test_user.id, place_id=places[0].id, type=EventType.SHARE),
    ]
    
    # Place 1: средние взаимодействия
    events.extend([
        Event(user_id=test_user.id, place_id=places[1].id, type=EventType.VIEW),
        Event(user_id=test_user.id, place_id=places[1].id, type=EventType.CLICK),
    ])
    
    # Place 2-4: по одному просмотру
    for i in range(2, 5):
        events.append(Event(user_id=test_user.id, place_id=places[i].id, type=EventType.VIEW))
    
    db_session.add_all(events)
    await db_session.commit()
    
    # Получаем аналитику
    analytics = await service.get_user_analytics(user_id=test_user.id)
    
    assert analytics['user_id'] == test_user.id
    assert analytics['total_events'] == 9
    assert analytics['views'] == 6
    assert analytics['clicks'] == 2
    assert analytics['saves'] == 1
    assert analytics['shares'] == 1
    assert analytics['places_interacted'] == 5
    assert len(analytics['top_places']) == 5
    
    # Place 0 должен быть первым в топе
    assert analytics['top_places'][0]['place_id'] == places[0].id
    assert analytics['top_places'][0]['event_count'] == 5


# ==================== Accuracy-тесты ====================

@pytest.mark.asyncio
async def test_accuracy_popular_places_calculation(db_session):
    """Accuracy-тест: проверка правильности расчета популярных мест"""
    service = AnalyticsService(db_session)
    
    # Создаем место
    place = Place(
        name="Accuracy Test Place",
        city="Санкт-Петербург",
        categories=["ресторан"],
        is_active=True
    )
    db_session.add(place)
    await db_session.commit()
    await db_session.refresh(place)
    
    # Создаем пользователей
    users = []
    for i in range(5):
        user = User(
            email=f"acc_user{i}@example.com",
            hashed_password=get_password_hash("password"),
            role=UserRole.USER,
            is_active=True
        )
        users.append(user)
    db_session.add_all(users)
    await db_session.commit()
    for user in users:
        await db_session.refresh(user)
    
    # Создаем точно известное количество событий
    # 10 просмотров от 5 пользователей (по 2 от каждого)
    # 5 кликов от 3 пользователей
    events = []
    for user in users:
        events.append(Event(user_id=user.id, place_id=place.id, type=EventType.VIEW))
        events.append(Event(user_id=user.id, place_id=place.id, type=EventType.VIEW))
    
    for user in users[:3]:
        events.append(Event(user_id=user.id, place_id=place.id, type=EventType.CLICK))
    
    db_session.add_all(events)
    await db_session.commit()
    
    # Получаем популярные места
    popular = await service.get_popular_places(limit=10)
    
    assert len(popular) == 1
    result = popular[0]
    assert result['place_id'] == place.id
    assert result['views'] == 10
    assert result['clicks'] == 5
    assert result['total_events'] == 15
    assert result['unique_users'] == 5


@pytest.mark.asyncio
async def test_accuracy_conversion_rates(db_session):
    """Accuracy-тест: проверка правильности расчета конверсий"""
    service = AnalyticsService(db_session)
    
    # Создаем место
    place = Place(
        name="Conversion Accuracy Place",
        city="Санкт-Петербург",
        categories=["ресторан"],
        is_active=True
    )
    db_session.add(place)
    await db_session.commit()
    await db_session.refresh(place)
    
    # Создаем точно известную воронку: 1000 просмотров -> 250 кликов -> 50 сохранений
    events = []
    for _ in range(1000):
        events.append(Event(place_id=place.id, type=EventType.VIEW))
    for _ in range(250):
        events.append(Event(place_id=place.id, type=EventType.CLICK))
    for _ in range(50):
        events.append(Event(place_id=place.id, type=EventType.SAVE))
    
    db_session.add_all(events)
    await db_session.commit()
    
    # Получаем метрики
    metrics = await service.get_conversion_metrics(place_id=place.id)
    
    # Проверяем точность расчетов
    assert metrics['views'] == 1000
    assert metrics['clicks'] == 250
    assert metrics['saves'] == 50
    
    # Конверсия view -> click: 250/1000 * 100 = 25%
    assert metrics['view_to_click_rate'] == 25.0
    
    # Конверсия click -> save: 50/250 * 100 = 20%
    assert metrics['click_to_save_rate'] == 20.0
    
    # Конверсия view -> save: 50/1000 * 100 = 5%
    assert metrics['view_to_save_rate'] == 5.0


@pytest.mark.asyncio
async def test_accuracy_trends_calculation(db_session):
    """Accuracy-тест: проверка правильности расчета трендов"""
    service = AnalyticsService(db_session)
    
    # Создаем место
    place = Place(
        name="Trends Accuracy Place",
        city="Санкт-Петербург",
        categories=["ресторан"],
        is_active=True
    )
    db_session.add(place)
    await db_session.commit()
    await db_session.refresh(place)
    
    now = datetime.utcnow()
    
    # Создаем точно известные периоды
    # Предыдущий период (8-14 дней назад): 20 событий
    # Текущий период (0-7 дней назад): 60 событий
    events = []
    
    # Предыдущий период
    for i in range(20):
        events.append(Event(
            place_id=place.id,
            type=EventType.VIEW,
            ts=now - timedelta(days=8 + (i % 7))
        ))
    
    # Текущий период
    for i in range(60):
        events.append(Event(
            place_id=place.id,
            type=EventType.VIEW,
            ts=now - timedelta(days=i % 7)
        ))
    
    db_session.add_all(events)
    await db_session.commit()
    
    # Получаем тренды
    trends = await service.get_trends(place_id=place.id, days=7)
    
    assert len(trends) == 1
    trend = trends[0]
    
    assert trend['place_id'] == place.id
    assert trend['current_period_count'] == 60
    assert trend['previous_period_count'] == 20
    assert trend['growth_absolute'] == 40
    
    # Рост: (60 - 20) / 20 * 100 = 200%
    assert trend['growth_rate'] == 200.0


@pytest.mark.asyncio
async def test_accuracy_user_analytics_calculation(db_session, test_user):
    """Accuracy-тест: проверка правильности расчета пользовательской аналитики"""
    service = AnalyticsService(db_session)
    
    # Создаем место
    place = Place(
        name="User Analytics Accuracy Place",
        city="Санкт-Петербург",
        categories=["ресторан"],
        is_active=True
    )
    db_session.add(place)
    await db_session.commit()
    await db_session.refresh(place)
    
    # Создаем точно известные события
    # 20 просмотров, 8 кликов, 3 сохранения, 1 шаринг
    events = []
    for _ in range(20):
        events.append(Event(user_id=test_user.id, place_id=place.id, type=EventType.VIEW))
    for _ in range(8):
        events.append(Event(user_id=test_user.id, place_id=place.id, type=EventType.CLICK))
    for _ in range(3):
        events.append(Event(user_id=test_user.id, place_id=place.id, type=EventType.SAVE))
    events.append(Event(user_id=test_user.id, place_id=place.id, type=EventType.SHARE))
    
    db_session.add_all(events)
    await db_session.commit()
    
    # Получаем аналитику
    analytics = await service.get_user_analytics(user_id=test_user.id)
    
    # Проверяем точность
    assert analytics['user_id'] == test_user.id
    assert analytics['total_events'] == 32
    assert analytics['views'] == 20
    assert analytics['clicks'] == 8
    assert analytics['saves'] == 3
    assert analytics['shares'] == 1
    assert analytics['places_interacted'] == 1
    
    # Конверсия view -> click: 8/20 * 100 = 40%
    assert analytics['view_to_click_rate'] == 40.0
    
    # Конверсия click -> save: 3/8 * 100 = 37.5%
    assert analytics['click_to_save_rate'] == pytest.approx(37.5, abs=0.1)
    
    # Проверяем топ места
    assert len(analytics['top_places']) == 1
    assert analytics['top_places'][0]['place_id'] == place.id
    assert analytics['top_places'][0]['event_count'] == 32


# ==================== API тесты ====================

@pytest.mark.asyncio
async def test_api_get_popular_places(async_client, db_session, test_place):
    """Тест API эндпоинта для популярных мест"""
    # Создаем события
    events = [
        Event(place_id=test_place.id, type=EventType.VIEW),
        Event(place_id=test_place.id, type=EventType.VIEW),
        Event(place_id=test_place.id, type=EventType.CLICK),
    ]
    db_session.add_all(events)
    await db_session.commit()
    
    # Вызываем API
    response = await async_client.get("/api/v1/analytics/popular?limit=10")
    
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) > 0
    assert 'place_id' in data[0]
    assert 'place_name' in data[0]
    assert 'total_events' in data[0]


@pytest.mark.asyncio
async def test_api_get_trends(async_client, db_session, test_place):
    """Тест API эндпоинта для трендов"""
    # Создаем события
    now = datetime.utcnow()
    events = [
        Event(place_id=test_place.id, type=EventType.VIEW, ts=now - timedelta(days=2)),
        Event(place_id=test_place.id, type=EventType.VIEW, ts=now - timedelta(days=3)),
    ]
    db_session.add_all(events)
    await db_session.commit()
    
    # Вызываем API
    response = await async_client.get("/api/v1/analytics/trends?days=7&limit=10")
    
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)


@pytest.mark.asyncio
async def test_api_get_conversion(async_client, db_session, test_place):
    """Тест API эндпоинта для конверсии"""
    # Создаем события
    events = [
        Event(place_id=test_place.id, type=EventType.VIEW),
        Event(place_id=test_place.id, type=EventType.CLICK),
        Event(place_id=test_place.id, type=EventType.SAVE),
    ]
    db_session.add_all(events)
    await db_session.commit()
    
    # Вызываем API
    response = await async_client.get("/api/v1/analytics/conversion")
    
    assert response.status_code == 200
    data = response.json()
    assert 'views' in data
    assert 'clicks' in data
    assert 'saves' in data
    assert 'view_to_click_rate' in data


@pytest.mark.asyncio
async def test_api_get_user_analytics(async_client, db_session, test_user, test_place, auth_headers):
    """Тест API эндпоинта для пользовательской аналитики"""
    # Создаем события
    events = [
        Event(user_id=test_user.id, place_id=test_place.id, type=EventType.VIEW),
        Event(user_id=test_user.id, place_id=test_place.id, type=EventType.CLICK),
    ]
    db_session.add_all(events)
    await db_session.commit()
    
    # Вызываем API
    response = await async_client.get(
        f"/api/v1/analytics/user/{test_user.id}",
        headers=auth_headers
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data['user_id'] == test_user.id
    assert 'views' in data
    assert 'clicks' in data
    assert 'top_places' in data


@pytest.mark.asyncio
async def test_api_get_my_analytics(async_client, db_session, test_user, test_place, auth_headers):
    """Тест API эндпоинта для собственной аналитики"""
    # Создаем события
    events = [
        Event(user_id=test_user.id, place_id=test_place.id, type=EventType.VIEW),
    ]
    db_session.add_all(events)
    await db_session.commit()
    
    # Вызываем API
    response = await async_client.get(
        "/api/v1/analytics/user/me",
        headers=auth_headers
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data['user_id'] == test_user.id




