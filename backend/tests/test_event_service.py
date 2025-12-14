"""
Unit-тесты для EventService
"""
import pytest
from app.services.event_service import EventService
from app.schemas.event import EventCreate
from app.models.enums import EventType
from app.models.place import Place
from app.models.user import User
from app.core.security import get_password_hash
from app.models.enums import UserRole
import json


@pytest.mark.asyncio
async def test_record_event(db_session, test_user, test_place):
    """Тест записи события"""
    service = EventService(db_session)
    
    event_data = EventCreate(place_id=test_place.id, type=EventType.VIEW)
    event = await service.record_event(event_data, test_user.id)
    
    assert event.id is not None
    assert event.user_id == test_user.id
    assert event.place_id == test_place.id
    assert event.type == EventType.VIEW


@pytest.mark.asyncio
async def test_record_event_anonymous(db_session, test_place):
    """Тест записи события анонимным пользователем"""
    service = EventService(db_session)
    
    event_data = EventCreate(place_id=test_place.id, type=EventType.CLICK)
    event = await service.record_event(event_data, None)
    
    assert event.id is not None
    assert event.user_id is None
    assert event.place_id == test_place.id
    assert event.type == EventType.CLICK


@pytest.mark.asyncio
async def test_get_user_events(db_session, test_user):
    """Тест получения событий пользователя"""
    from app.models.event import Event
    
    service = EventService(db_session)
    
    # Создаем места
    place1 = Place(
        name="Place 1",
        city="Санкт-Петербург",
        categories=["ресторан"],
        is_active=True
    )
    place2 = Place(
        name="Place 2",
        city="Санкт-Петербург",
        categories=["кафе"],
        is_active=True
    )
    db_session.add_all([place1, place2])
    await db_session.commit()
    await db_session.refresh(place1)
    await db_session.refresh(place2)
    
    # Создаем события
    event1 = Event(user_id=test_user.id, place_id=place1.id, type=EventType.VIEW)
    event2 = Event(user_id=test_user.id, place_id=place2.id, type=EventType.CLICK)
    db_session.add_all([event1, event2])
    await db_session.commit()
    
    # Получаем события
    events = await service.get_user_events(test_user.id)
    assert len(events) >= 2
    assert all(e.user_id == test_user.id for e in events)


@pytest.mark.asyncio
async def test_get_user_events_filtered(db_session, test_user):
    """Тест получения событий пользователя с фильтром по типу"""
    from app.models.event import Event
    
    service = EventService(db_session)
    
    # Создаем место
    place = Place(
        name="Test Place",
        city="Санкт-Петербург",
        categories=["ресторан"],
        is_active=True
    )
    db_session.add(place)
    await db_session.commit()
    await db_session.refresh(place)
    
    # Создаем события разных типов
    event1 = Event(user_id=test_user.id, place_id=place.id, type=EventType.VIEW)
    event2 = Event(user_id=test_user.id, place_id=place.id, type=EventType.CLICK)
    db_session.add_all([event1, event2])
    await db_session.commit()
    
    # Получаем только VIEW события
    events = await service.get_user_events(test_user.id, event_type=EventType.VIEW)
    assert all(e.type == EventType.VIEW for e in events)


@pytest.mark.asyncio
async def test_get_place_events(db_session, test_place):
    """Тест получения событий для места"""
    from app.models.event import Event
    from app.models.user import User
    from app.core.security import get_password_hash
    from app.models.enums import UserRole
    
    service = EventService(db_session)
    
    # Создаем пользователя
    user = User(
        email="test2@example.com",
        hashed_password=get_password_hash("password"),
        role=UserRole.USER,
        is_active=True
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    
    # Создаем события
    event1 = Event(user_id=user.id, place_id=test_place.id, type=EventType.VIEW)
    event2 = Event(user_id=None, place_id=test_place.id, type=EventType.CLICK)
    db_session.add_all([event1, event2])
    await db_session.commit()
    
    # Получаем события для места
    events = await service.get_place_events(test_place.id)
    assert len(events) >= 2
    assert all(e.place_id == test_place.id for e in events)


@pytest.mark.asyncio
async def test_get_user_place_interactions(db_session, test_user):
    """Тест получения взаимодействий пользователя с местами"""
    from app.models.event import Event
    
    service = EventService(db_session)
    
    # Создаем места
    place1 = Place(
        name="Place 1",
        city="Санкт-Петербург",
        categories=["ресторан"],
        is_active=True
    )
    place2 = Place(
        name="Place 2",
        city="Санкт-Петербург",
        categories=["кафе"],
        is_active=True
    )
    db_session.add_all([place1, place2])
    await db_session.commit()
    await db_session.refresh(place1)
    await db_session.refresh(place2)
    
    # Создаем события
    event1 = Event(user_id=test_user.id, place_id=place1.id, type=EventType.VIEW)
    event2 = Event(user_id=test_user.id, place_id=place1.id, type=EventType.CLICK)
    event3 = Event(user_id=test_user.id, place_id=place2.id, type=EventType.SAVE)
    db_session.add_all([event1, event2, event3])
    await db_session.commit()
    
    # Получаем взаимодействия
    interactions = await service.get_user_place_interactions(test_user.id)
    
    assert place1.id in interactions
    assert place2.id in interactions
    assert EventType.VIEW in interactions[place1.id] or EventType.CLICK in interactions[place1.id]
    assert EventType.SAVE in interactions[place2.id]


@pytest.mark.asyncio
async def test_get_all_user_interactions(db_session):
    """Тест получения всех взаимодействий для user-item матрицы"""
    from app.models.event import Event
    from app.models.user import User
    from app.core.security import get_password_hash
    from app.models.enums import UserRole
    
    service = EventService(db_session)
    
    # Создаем пользователей
    user1 = User(
        email="user1@example.com",
        hashed_password=get_password_hash("password"),
        role=UserRole.USER,
        is_active=True
    )
    user2 = User(
        email="user2@example.com",
        hashed_password=get_password_hash("password"),
        role=UserRole.USER,
        is_active=True
    )
    db_session.add_all([user1, user2])
    await db_session.commit()
    await db_session.refresh(user1)
    await db_session.refresh(user2)
    
    # Создаем места
    place1 = Place(
        name="Place 1",
        city="Санкт-Петербург",
        categories=["ресторан"],
        is_active=True
    )
    place2 = Place(
        name="Place 2",
        city="Санкт-Петербург",
        categories=["кафе"],
        is_active=True
    )
    db_session.add_all([place1, place2])
    await db_session.commit()
    await db_session.refresh(place1)
    await db_session.refresh(place2)
    
    # Создаем события с разными весами
    event1 = Event(user_id=user1.id, place_id=place1.id, type=EventType.VIEW)  # weight 1.0
    event2 = Event(user_id=user1.id, place_id=place2.id, type=EventType.CLICK)  # weight 2.0
    event3 = Event(user_id=user2.id, place_id=place1.id, type=EventType.SAVE)  # weight 3.0
    db_session.add_all([event1, event2, event3])
    await db_session.commit()
    
    # Получаем user-item матрицу
    matrix = await service.get_all_user_interactions()
    
    assert user1.id in matrix
    assert user2.id in matrix
    assert place1.id in matrix[user1.id]
    assert place2.id in matrix[user1.id]
    assert place1.id in matrix[user2.id]
    
    # Проверяем веса
    assert matrix[user1.id][place1.id] == 1.0  # VIEW
    assert matrix[user1.id][place2.id] == 2.0  # CLICK
    assert matrix[user2.id][place1.id] == 3.0  # SAVE


@pytest.mark.asyncio
async def test_get_analytics_aggregation(db_session, test_user):
    """Integration-тест: проверка агрегации событий для аналитики"""
    from app.models.event import Event
    
    service = EventService(db_session)
    
    # Создаем места
    place1 = Place(
        name="Place 1",
        city="Санкт-Петербург",
        categories=["ресторан"],
        is_active=True
    )
    place2 = Place(
        name="Place 2",
        city="Санкт-Петербург",
        categories=["кафе"],
        is_active=True
    )
    db_session.add_all([place1, place2])
    await db_session.commit()
    await db_session.refresh(place1)
    await db_session.refresh(place2)
    
    # Создаем другого пользователя
    user2 = User(
        email="user2@example.com",
        hashed_password=get_password_hash("password"),
        role=UserRole.USER,
        is_active=True
    )
    db_session.add(user2)
    await db_session.commit()
    await db_session.refresh(user2)
    
    # Создаем события для агрегации
    # Place 1: 3 VIEW (2 от user1, 1 от user2), 1 CLICK (от user1)
    # Place 2: 2 VIEW (от user1 и user2), 1 SAVE (от user1)
    events = [
        Event(user_id=test_user.id, place_id=place1.id, type=EventType.VIEW),
        Event(user_id=test_user.id, place_id=place1.id, type=EventType.VIEW),
        Event(user_id=user2.id, place_id=place1.id, type=EventType.VIEW),
        Event(user_id=test_user.id, place_id=place1.id, type=EventType.CLICK),
        Event(user_id=test_user.id, place_id=place2.id, type=EventType.VIEW),
        Event(user_id=user2.id, place_id=place2.id, type=EventType.VIEW),
        Event(user_id=test_user.id, place_id=place2.id, type=EventType.SAVE),
    ]
    db_session.add_all(events)
    await db_session.commit()
    
    # Получаем аналитику для всех мест
    analytics = await service.get_analytics()
    
    # Проверяем, что есть данные
    assert len(analytics) > 0
    
    # Находим записи для place1
    place1_analytics = [a for a in analytics if a['place_id'] == place1.id]
    assert len(place1_analytics) > 0
    
    # Проверяем VIEW для place1
    place1_view = [a for a in place1_analytics if a['event_type'] == 'view']
    assert len(place1_view) == 1
    assert place1_view[0]['count'] == 3
    assert place1_view[0]['unique_users'] == 2  # user1 и user2
    
    # Проверяем CLICK для place1
    place1_click = [a for a in place1_analytics if a['event_type'] == 'click']
    assert len(place1_click) == 1
    assert place1_click[0]['count'] == 1
    assert place1_click[0]['unique_users'] == 1  # только user1
    
    # Проверяем фильтрацию по place_id
    place1_only_analytics = await service.get_analytics(place_id=place1.id)
    assert all(a['place_id'] == place1.id for a in place1_only_analytics)
    
    # Проверяем фильтрацию по типу события
    view_analytics = await service.get_analytics(event_type=EventType.VIEW)
    assert all(a['event_type'] == 'view' for a in view_analytics)


@pytest.mark.asyncio
async def test_analytics_data_correctness(db_session):
    """Analytics-тест: проверка корректности данных для аналитики"""
    from app.models.event import Event
    from app.models.user import User
    from app.core.security import get_password_hash
    from app.models.enums import UserRole
    
    service = EventService(db_session)
    
    # Создаем место
    place = Place(
        name="Analytics Test Place",
        city="Санкт-Петербург",
        categories=["ресторан"],
        is_active=True
    )
    db_session.add(place)
    await db_session.commit()
    await db_session.refresh(place)
    
    # Создаем нескольких пользователей
    users = []
    for i in range(5):
        user = User(
            email=f"analytics_user{i}@example.com",
            hashed_password=get_password_hash("password"),
            role=UserRole.USER,
            is_active=True
        )
        users.append(user)
    db_session.add_all(users)
    await db_session.commit()
    for user in users:
        await db_session.refresh(user)
    
    # Создаем события:
    # - 10 VIEW от 5 разных пользователей (по 2 от каждого)
    # - 3 CLICK от 3 разных пользователей
    # - 2 SAVE от 2 разных пользователей
    # - 1 SHARE от 1 пользователя
    events = []
    
    # VIEW события
    for user in users:
        events.append(Event(user_id=user.id, place_id=place.id, type=EventType.VIEW))
        events.append(Event(user_id=user.id, place_id=place.id, type=EventType.VIEW))
    
    # CLICK события
    for user in users[:3]:
        events.append(Event(user_id=user.id, place_id=place.id, type=EventType.CLICK))
    
    # SAVE события
    for user in users[:2]:
        events.append(Event(user_id=user.id, place_id=place.id, type=EventType.SAVE))
    
    # SHARE событие
    events.append(Event(user_id=users[0].id, place_id=place.id, type=EventType.SHARE))
    
    # Также добавляем анонимные события
    events.append(Event(user_id=None, place_id=place.id, type=EventType.VIEW))
    events.append(Event(user_id=None, place_id=place.id, type=EventType.VIEW))
    
    db_session.add_all(events)
    await db_session.commit()
    
    # Получаем аналитику для места
    analytics = await service.get_analytics(place_id=place.id)
    
    # Проверяем структуру данных
    assert len(analytics) == 4  # VIEW, CLICK, SAVE, SHARE
    
    # Проверяем VIEW
    view_data = next((a for a in analytics if a['event_type'] == 'view'), None)
    assert view_data is not None
    assert view_data['place_id'] == place.id
    assert view_data['count'] == 12  # 10 от пользователей + 2 анонимных
    assert view_data['unique_users'] == 5  # 5 уникальных пользователей (анонимные не считаются)
    
    # Проверяем CLICK
    click_data = next((a for a in analytics if a['event_type'] == 'click'), None)
    assert click_data is not None
    assert click_data['count'] == 3
    assert click_data['unique_users'] == 3
    
    # Проверяем SAVE
    save_data = next((a for a in analytics if a['event_type'] == 'save'), None)
    assert save_data is not None
    assert save_data['count'] == 2
    assert save_data['unique_users'] == 2
    
    # Проверяем SHARE
    share_data = next((a for a in analytics if a['event_type'] == 'share'), None)
    assert share_data is not None
    assert share_data['count'] == 1
    assert share_data['unique_users'] == 1
    
    # Проверяем, что все записи имеют правильную структуру
    for item in analytics:
        assert 'place_id' in item
        assert 'event_type' in item
        assert 'count' in item
        assert 'unique_users' in item
        assert isinstance(item['place_id'], int)
        assert isinstance(item['event_type'], str)
        assert isinstance(item['count'], int)
        assert isinstance(item['unique_users'], int)
        assert item['count'] > 0
        assert item['unique_users'] >= 0
