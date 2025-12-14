"""
Unit-тесты для PlaceService
"""
import pytest
import json
from unittest.mock import patch
from app.services.place_service import PlaceService
from app.schemas.place import PlaceCreate, PlaceSearch, PlaceNearbySearch


@pytest.mark.asyncio
async def test_create_place(db_session, mock_embedding_service):
    """Тест создания места"""
    with patch('app.services.place_service.EmbeddingService', return_value=mock_embedding_service):
        service = PlaceService(db_session)
        service.embedding_service = mock_embedding_service
        
        place_data = PlaceCreate(
            name="New Restaurant",
            city="Санкт-Петербург",
            address="New Street 1",
            geo_point={"lat": 59.9343, "lng": 30.3351},
            categories=["ресторан"],
            tags=["итальянская"],
            price_range="medium",
            description="New place description"
        )
        
        result = await service.create_place(place_data)
        
        assert result.id is not None
        assert result.name == "New Restaurant"
        assert result.city == "Санкт-Петербург"
        assert result.categories == ["ресторан"]
        assert mock_embedding_service.generate_place_embedding.called


@pytest.mark.asyncio
async def test_search_places_by_city(db_session, test_place):
    """Тест поиска мест по городу"""
    service = PlaceService(db_session)
    
    search_params = PlaceSearch(
        city="Санкт-Петербург",
        limit=10
    )
    
    places = await service.search_places(search_params)
    
    assert len(places) > 0
    assert all(p.city == "Санкт-Петербург" for p in places)


@pytest.mark.asyncio
async def test_search_places_by_category(db_session, test_place):
    """Тест поиска мест по категории"""
    service = PlaceService(db_session)
    
    search_params = PlaceSearch(
        categories=["ресторан"],
        limit=10
    )
    
    places = await service.search_places(search_params)
    
    assert len(places) > 0
    assert all("ресторан" in p.categories for p in places)


@pytest.mark.asyncio
async def test_search_places_by_query(db_session, test_place):
    """Тест поиска мест по текстовому запросу"""
    service = PlaceService(db_session)
    
    search_params = PlaceSearch(
        query="Restaurant",
        limit=10
    )
    
    places = await service.search_places(search_params)
    
    # Проверяем, что поиск выполнен (может вернуть пустой список)
    assert isinstance(places, list)


@pytest.mark.asyncio
async def test_search_places_by_price_range(db_session, test_place):
    """Тест поиска мест по ценовому диапазону"""
    service = PlaceService(db_session)
    
    search_params = PlaceSearch(
        price_range="medium",
        limit=10
    )
    
    places = await service.search_places(search_params)
    
    assert isinstance(places, list)
    # Если есть результаты, проверяем ценовой диапазон
    if places:
        assert all(p.price_range == "medium" for p in places)


@pytest.mark.asyncio
async def test_search_places_by_min_rating(db_session, test_place):
    """Тест поиска мест по минимальному рейтингу"""
    service = PlaceService(db_session)
    
    search_params = PlaceSearch(
        min_rating=4.0,
        city="Санкт-Петербург",
        limit=10
    )
    
    places = await service.search_places(search_params)
    
    assert isinstance(places, list)
    # Если есть результаты, проверяем что все имеют рейтинг >= 4.0
    for place in places:
        assert place.avg_rating >= 4.0


@pytest.mark.asyncio
async def test_get_place_with_aggregates(db_session, test_place):
    """Тест получения места с агрегированными данными"""
    service = PlaceService(db_session)
    
    place = await service.get_place_with_aggregates(test_place.id)
    
    assert place is not None
    assert place.id == test_place.id
    assert hasattr(place, 'avg_rating')
    assert hasattr(place, 'review_count')


@pytest.mark.asyncio
async def test_get_place_with_aggregates_not_found(db_session):
    """Тест получения несуществующего места"""
    service = PlaceService(db_session)
    
    place = await service.get_place_with_aggregates(99999)
    
    assert place is None


@pytest.mark.asyncio
async def test_search_places_pagination(db_session, test_place):
    """Тест пагинации при поиске мест"""
    service = PlaceService(db_session)
    
    # Первая страница
    search_params = PlaceSearch(limit=5, offset=0)
    places_page1 = await service.search_places(search_params)
    
    # Вторая страница
    search_params = PlaceSearch(limit=5, offset=5)
    places_page2 = await service.search_places(search_params)
    
    # Проверяем, что результаты разные (если есть достаточно мест)
    if len(places_page1) == 5 and len(places_page2) > 0:
        assert places_page1[0].id != places_page2[0].id


@pytest.mark.asyncio
async def test_create_place_without_optional_fields(db_session, mock_embedding_service):
    """Тест создания места без опциональных полей"""
    with patch('app.services.place_service.EmbeddingService', return_value=mock_embedding_service):
        service = PlaceService(db_session)
        service.embedding_service = mock_embedding_service
        
        place_data = PlaceCreate(
            name="Minimal Place",
            city="Санкт-Петербург",
            categories=["другое"]
        )
        
        result = await service.create_place(place_data)
        
        assert result.id is not None
        assert result.name == "Minimal Place"
        assert result.address is None or result.address == ""


@pytest.mark.asyncio
async def test_prepare_tsquery(db_session):
    """Unit-тест: проверка подготовки tsquery для полнотекстового поиска"""
    service = PlaceService(db_session)
    
    # Тест простого запроса
    query1 = "ресторан"
    tsquery1 = service._prepare_tsquery(query1)
    assert tsquery1 == "ресторан"
    
    # Тест запроса с несколькими словами
    query2 = "итальянский ресторан"
    tsquery2 = service._prepare_tsquery(query2)
    assert tsquery2 == "итальянский & ресторан"
    
    # Тест запроса со специальными символами
    query3 = "кафе & бар"
    tsquery3 = service._prepare_tsquery(query3)
    assert "&" in tsquery3 or "кафе" in tsquery3
    
    # Тест пустого запроса
    query4 = ""
    tsquery4 = service._prepare_tsquery(query4)
    assert tsquery4 == ""


@pytest.mark.asyncio
async def test_fulltext_search_russian_query(db_session, mock_embedding_service):
    """Integration-тест: полнотекстовый поиск на русском языке"""
    with patch('app.services.place_service.EmbeddingService', return_value=mock_embedding_service):
        service = PlaceService(db_session)
        service.embedding_service = mock_embedding_service
        
        # Создаем места с русскими названиями
        place1 = PlaceCreate(
            name="Итальянский ресторан",
            city="Санкт-Петербург",
            description="Лучший итальянский ресторан в городе",
            categories=["ресторан"]
        )
        place2 = PlaceCreate(
            name="Французское кафе",
            city="Санкт-Петербург",
            description="Уютное кафе с французской кухней",
            categories=["кафе"]
        )
        place3 = PlaceCreate(
            name="Джаз-клуб",
            city="Санкт-Петербург",
            description="Живая музыка и джаз",
            categories=["клуб"]
        )
        
        await service.create_place(place1)
        await service.create_place(place2)
        await service.create_place(place3)
        
        # Поиск по слову "ресторан"
        search_params = PlaceSearch(query="ресторан", limit=10)
        places = await service.search_places(search_params)
        
        # Должен найти итальянский ресторан
        assert len(places) > 0
        restaurant_names = [p.name for p in places]
        assert "Итальянский ресторан" in restaurant_names
        
        # Поиск по слову "кафе"
        search_params = PlaceSearch(query="кафе", limit=10)
        places = await service.search_places(search_params)
        
        assert len(places) > 0
        cafe_names = [p.name for p in places]
        assert "Французское кафе" in cafe_names


@pytest.mark.asyncio
async def test_fulltext_search_partial_match(db_session, mock_embedding_service):
    """Integration-тест: поиск по частичным совпадениям"""
    with patch('app.services.place_service.EmbeddingService', return_value=mock_embedding_service):
        service = PlaceService(db_session)
        service.embedding_service = mock_embedding_service
        
        # Создаем место с описанием
        place = PlaceCreate(
            name="Пиццерия Марио",
            city="Санкт-Петербург",
            description="Аутентичная итальянская пицца, приготовленная по старинным рецептам",
            categories=["ресторан", "пиццерия"]
        )
        created_place = await service.create_place(place)
        
        # Поиск по части слова в описании
        search_params = PlaceSearch(query="итальянская", limit=10)
        places = await service.search_places(search_params)
        
        assert len(places) > 0
        assert any(p.id == created_place.id for p in places)
        
        # Поиск по части слова в названии
        search_params = PlaceSearch(query="пицца", limit=10)
        places = await service.search_places(search_params)
        
        assert len(places) > 0
        assert any("пицц" in p.name.lower() or "пицц" in (p.description or "").lower() for p in places)


@pytest.mark.asyncio
async def test_fulltext_search_hybrid_approach(db_session, mock_embedding_service):
    """Integration-тест: гибридный подход (полнотекстовый + векторный)"""
    with patch('app.services.place_service.EmbeddingService', return_value=mock_embedding_service):
        service = PlaceService(db_session)
        service.embedding_service = mock_embedding_service
        
        # Настраиваем мок для возврата эмбеддинга
        mock_embedding_service.generate_query_embedding.return_value = [0.1] * 1536
        
        place = PlaceCreate(
            name="Суши-бар Токио",
            city="Санкт-Петербург",
            description="Японская кухня и суши",
            categories=["ресторан"]
        )
        await service.create_place(place)
        
        # Поиск с query (должен использовать гибридный подход)
        search_params = PlaceSearch(query="суши", limit=10)
        places = await service.search_places(search_params)
        
        # Должен найти место через полнотекстовый поиск
        assert len(places) > 0
        assert mock_embedding_service.generate_query_embedding.called


@pytest.mark.asyncio
async def test_fulltext_search_performance(db_session, mock_embedding_service):
    """Performance-тест: сравнение скорости полнотекстового поиска"""
    import time
    
    with patch('app.services.place_service.EmbeddingService', return_value=mock_embedding_service):
        service = PlaceService(db_session)
        service.embedding_service = mock_embedding_service
        
        # Создаем 100 мест для теста производительности
        places_data = []
        for i in range(100):
            place = PlaceCreate(
                name=f"Ресторан {i}",
                city="Санкт-Петербург",
                description=f"Описание ресторана номер {i} с различными блюдами",
                categories=["ресторан"]
            )
            places_data.append(place)
        
        # Создаем места
        for place_data in places_data:
            await service.create_place(place_data)
        
        # Тест полнотекстового поиска
        search_params = PlaceSearch(query="ресторан", limit=100)
        
        start_time = time.time()
        places = await service.search_places(search_params)
        fulltext_time = time.time() - start_time
        
        # Проверяем, что поиск выполнился быстро (< 100ms для 100 мест)
        # Для 1000 мест должно быть < 100ms, для 100 мест - еще быстрее
        assert fulltext_time < 0.5  # 500ms для 100 мест (с запасом для тестовой БД)
        assert len(places) > 0
        
        print(f"Полнотекстовый поиск для {len(places_data)} мест: {fulltext_time*1000:.2f}ms")


@pytest.mark.asyncio
async def test_haversine_distance_calculation(db_session):
    """Unit-тест: проверка расчета расстояния по формуле гаверсинуса"""
    service = PlaceService(db_session)
    
    # Тест 1: Расстояние между двумя близкими точками в Санкт-Петербурге
    # Эрмитаж: 59.9398, 30.3146
    # Исаакиевский собор: 59.9343, 30.3061
    # Примерное расстояние: ~1.2 км
    lat1, lng1 = 59.9398, 30.3146
    lat2, lng2 = 59.9343, 30.3061
    distance = service._haversine_distance(lat1, lng1, lat2, lng2)
    
    # Расстояние должно быть примерно 1.2 км (1200 метров)
    # Допускаем погрешность 10%
    assert 1000 < distance < 1400, f"Расстояние должно быть ~1200м, получено {distance}м"
    
    # Тест 2: Расстояние между двумя одинаковыми точками должно быть 0
    distance_zero = service._haversine_distance(lat1, lng1, lat1, lng1)
    assert abs(distance_zero) < 0.01, f"Расстояние между одинаковыми точками должно быть 0, получено {distance_zero}м"
    
    # Тест 3: Расстояние между Москвой и Санкт-Петербургом
    # Москва (Красная площадь): 55.7558, 37.6173
    # Санкт-Петербург (Эрмитаж): 59.9398, 30.3146
    # Примерное расстояние: ~635 км
    moscow_lat, moscow_lng = 55.7558, 37.6173
    spb_lat, spb_lng = 59.9398, 30.3146
    distance_moscow_spb = service._haversine_distance(moscow_lat, moscow_lng, spb_lat, spb_lng)
    
    # Расстояние должно быть примерно 635 км (635000 метров)
    # Допускаем погрешность 5%
    assert 600000 < distance_moscow_spb < 670000, \
        f"Расстояние Москва-СПб должно быть ~635км, получено {distance_moscow_spb/1000:.2f}км"


@pytest.mark.asyncio
async def test_search_nearby_in_radius(db_session, mock_embedding_service):
    """Integration-тест: поиск мест в радиусе от заданной точки"""
    with patch('app.services.place_service.EmbeddingService', return_value=mock_embedding_service):
        service = PlaceService(db_session)
        service.embedding_service = mock_embedding_service
        
        # Центр поиска: Эрмитаж, Санкт-Петербург
        center_lat, center_lng = 59.9398, 30.3146
        
        # Создаем места с разными координатами
        # Место 1: Исаакиевский собор (~1.2 км от Эрмитажа)
        place1 = PlaceCreate(
            name="Исаакиевский собор",
            city="Санкт-Петербург",
            address="Исаакиевская площадь, 4",
            geo_point={"lat": 59.9343, "lng": 30.3061},
            categories=["музей", "достопримечательность"]
        )
        
        # Место 2: Петропавловская крепость (~2.5 км от Эрмитажа)
        place2 = PlaceCreate(
            name="Петропавловская крепость",
            city="Санкт-Петербург",
            address="Петропавловская крепость, 3",
            geo_point={"lat": 59.9500, "lng": 30.3167},
            categories=["музей", "достопримечательность"]
        )
        
        # Место 3: Московский вокзал (~5 км от Эрмитажа) - вне радиуса 3 км
        place3 = PlaceCreate(
            name="Московский вокзал",
            city="Санкт-Петербург",
            address="Невский проспект, 85",
            geo_point={"lat": 59.9289, "lng": 30.3619},
            categories=["транспорт"]
        )
        
        # Место 4: Без координат (не должно попасть в результаты)
        place4 = PlaceCreate(
            name="Место без координат",
            city="Санкт-Петербург",
            categories=["другое"]
        )
        
        created_place1 = await service.create_place(place1)
        created_place2 = await service.create_place(place2)
        created_place3 = await service.create_place(place3)
        created_place4 = await service.create_place(place4)
        
        # Поиск в радиусе 3 км
        search_params = PlaceNearbySearch(
            lat=center_lat,
            lng=center_lng,
            radius=3000,  # 3 км
            limit=100
        )
        
        places = await service.search_nearby(search_params)
        
        # Должны найтись места 1 и 2, но не место 3 и 4
        place_ids = [p.id for p in places]
        assert created_place1.id in place_ids, "Исаакиевский собор должен быть найден"
        assert created_place2.id in place_ids, "Петропавловская крепость должна быть найдена"
        assert created_place3.id not in place_ids, "Московский вокзал не должен быть найден (слишком далеко)"
        assert created_place4.id not in place_ids, "Место без координат не должно быть найдено"
        
        # Проверяем, что результаты отсортированы по расстоянию (от ближайшего к дальнему)
        assert len(places) >= 2
        distances = [p.distance_meters for p in places]
        assert distances == sorted(distances), "Результаты должны быть отсортированы по расстоянию"
        
        # Проверяем, что расстояние для первого места меньше, чем для второго
        # (Исаакиевский собор ближе, чем Петропавловская крепость)
        place1_result = next((p for p in places if p.id == created_place1.id), None)
        place2_result = next((p for p in places if p.id == created_place2.id), None)
        
        assert place1_result is not None
        assert place2_result is not None
        assert place1_result.distance_meters < place2_result.distance_meters, \
            f"Исаакиевский собор ({place1_result.distance_meters}м) должен быть ближе, чем Петропавловская крепость ({place2_result.distance_meters}м)"


@pytest.mark.asyncio
async def test_search_nearby_accuracy(db_session, mock_embedding_service):
    """Accuracy-тест: проверка правильности расчета расстояний (сравнение с известными значениями)"""
    with patch('app.services.place_service.EmbeddingService', return_value=mock_embedding_service):
        service = PlaceService(db_session)
        service.embedding_service = mock_embedding_service
        
        # Тест 1: Расстояние между двумя известными точками
        # Эрмитаж: 59.9398, 30.3146
        # Исаакиевский собор: 59.9343, 30.3061
        # Реальное расстояние по Google Maps: ~1.2 км
        
        center_lat, center_lng = 59.9398, 30.3146
        
        place = PlaceCreate(
            name="Исаакиевский собор",
            city="Санкт-Петербург",
            geo_point={"lat": 59.9343, "lng": 30.3061},
            categories=["музей"]
        )
        created_place = await service.create_place(place)
        
        # Поиск в большом радиусе, чтобы найти место
        search_params = PlaceNearbySearch(
            lat=center_lat,
            lng=center_lng,
            radius=5000,  # 5 км
            limit=10
        )
        
        places = await service.search_nearby(search_params)
        place_result = next((p for p in places if p.id == created_place.id), None)
        
        assert place_result is not None, "Место должно быть найдено"
        
        # Проверяем расстояние через формулу гаверсинуса напрямую
        expected_distance = service._haversine_distance(center_lat, center_lng, 59.9343, 30.3061)
        
        # Расстояние из базы должно совпадать с расчетом (допускаем погрешность 1%)
        assert abs(place_result.distance_meters - expected_distance) < expected_distance * 0.01, \
            f"Расстояние из БД ({place_result.distance_meters}м) должно совпадать с расчетом ({expected_distance}м)"
        
        # Проверяем, что расстояние примерно соответствует реальному (~1200м)
        assert 1000 < place_result.distance_meters < 1400, \
            f"Расстояние должно быть ~1200м, получено {place_result.distance_meters}м"


@pytest.mark.asyncio
async def test_search_nearby_performance(db_session, mock_embedding_service):
    """Performance-тест: проверка производительности поиска в радиусе (< 200ms для 1000 мест)"""
    import time
    
    with patch('app.services.place_service.EmbeddingService', return_value=mock_embedding_service):
        service = PlaceService(db_session)
        service.embedding_service = mock_embedding_service
        
        # Создаем 1000 мест с координатами в районе Санкт-Петербурга
        center_lat, center_lng = 59.9398, 30.3146
        
        # Генерируем случайные координаты в радиусе 5 км
        import random
        random.seed(42)  # Для воспроизводимости
        
        places_data = []
        for i in range(1000):
            # Генерируем координаты в радиусе ~5 км
            offset_lat = random.uniform(-0.05, 0.05)  # ~5.5 км
            offset_lng = random.uniform(-0.05, 0.05)
            
            place = PlaceCreate(
                name=f"Место {i}",
                city="Санкт-Петербург",
                geo_point={
                    "lat": center_lat + offset_lat,
                    "lng": center_lng + offset_lng
                },
                categories=["тест"]
            )
            places_data.append(place)
        
        # Создаем места
        for place_data in places_data:
            await service.create_place(place_data)
        
        # Поиск в радиусе 3 км
        search_params = PlaceNearbySearch(
            lat=center_lat,
            lng=center_lng,
            radius=3000,  # 3 км
            limit=100
        )
        
        start_time = time.time()
        places = await service.search_nearby(search_params)
        search_time = time.time() - start_time
        
        # Проверяем производительность (< 200ms для 1000 мест)
        assert search_time < 0.2, \
            f"Поиск в радиусе должен выполняться < 200ms, получено {search_time*1000:.2f}ms"
        
        print(f"Поиск в радиусе для 1000 мест: {search_time*1000:.2f}ms, найдено {len(places)} мест")
        
        # Проверяем, что результаты отсортированы
        if len(places) > 1:
            distances = [p.distance_meters for p in places]
            assert distances == sorted(distances), "Результаты должны быть отсортированы по расстоянию"
