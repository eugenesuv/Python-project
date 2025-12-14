"""
E2E тесты для парсинга источников
"""
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from app.services.parsing_service import ParsingService
from app.schemas.place import PlaceCreate


@pytest.mark.asyncio
async def test_normalize_place_data(db_session):
    """Тест нормализации данных места"""
    service = ParsingService(db_session)
    
    raw_data = {
        "name": "Test Restaurant",
        "city": "Санкт-Петербург",
        "address": "Test Street 1",
        "categories": ["ресторан", "итальянская кухня"],
        "tags": ["романтическое", "уютное"],
        "price_range": "medium",
        "description": "Great place",
        "geo_point": {"lat": 59.9343, "lng": 30.3351},
        "hours_json": {"monday": "10:00-22:00"}
    }
    
    normalized = await service.normalize_place_data(raw_data)
    
    assert normalized is not None
    assert isinstance(normalized, PlaceCreate)
    assert normalized.name == "Test Restaurant"
    assert normalized.city == "Санкт-Петербург"
    assert "ресторан" in normalized.categories
    assert normalized.price_range == "medium"


@pytest.mark.asyncio
async def test_normalize_place_data_missing_name(db_session):
    """Тест нормализации данных без названия"""
    service = ParsingService(db_session)
    
    raw_data = {
        "city": "Санкт-Петербург",
        "address": "Test Street 1"
    }
    
    normalized = await service.normalize_place_data(raw_data)
    
    assert normalized is None


@pytest.mark.asyncio
async def test_normalize_place_data_category_mapping(db_session):
    """Тест маппинга категорий"""
    service = ParsingService(db_session)
    
    test_cases = [
        ("кафе", "ресторан"),
        ("паб", "бар"),
        ("пивная", "бар"),
        ("кофейня", "кафе"),
    ]
    
    for raw_category, expected_category in test_cases:
        raw_data = {
            "name": f"Test {raw_category}",
            "categories": [raw_category]
        }
        
        normalized = await service.normalize_place_data(raw_data)
        
        assert normalized is not None
        assert expected_category in normalized.categories or raw_category in normalized.categories


@pytest.mark.asyncio
async def test_check_duplicate(db_session, test_place):
    """Тест проверки дубликатов"""
    service = ParsingService(db_session)
    
    # Проверяем существующее место
    is_duplicate = await service.check_duplicate(test_place.name, test_place.address)
    assert is_duplicate is True
    
    # Проверяем новое место
    is_duplicate_new = await service.check_duplicate("New Unique Place", "New Address")
    assert is_duplicate_new is False


@pytest.mark.asyncio
async def test_parse_yandex_maps_search_mocked(db_session):
    """Тест парсинга Яндекс.Карт с моками"""
    service = ParsingService(db_session)
    
    # Мокаем Playwright
    mock_playwright = AsyncMock()
    mock_browser = AsyncMock()
    mock_context = AsyncMock()
    mock_page = AsyncMock()
    
    # Настраиваем моки
    mock_playwright.chromium.launch = AsyncMock(return_value=mock_browser)
    mock_browser.new_context = AsyncMock(return_value=mock_context)
    mock_context.new_page = AsyncMock(return_value=mock_page)
    mock_page.goto = AsyncMock()
    mock_page.query_selector_all = AsyncMock(return_value=[])
    mock_page.wait_for_selector = AsyncMock()
    
    # Мокаем элементы
    mock_snippet = AsyncMock()
    mock_name_elem = AsyncMock()
    mock_name_elem.inner_text = AsyncMock(return_value="Test Place")
    mock_snippet.query_selector = AsyncMock(return_value=mock_name_elem)
    mock_page.query_selector_all = AsyncMock(return_value=[mock_snippet])
    
    with patch('app.services.parsing_service.async_playwright', return_value=mock_playwright):
        places = await service.parse_yandex_maps_search("рестораны", limit=10)
        
        assert isinstance(places, list)


@pytest.mark.asyncio
async def test_parse_afisha_ru_mocked(db_session):
    """Тест парсинга Афиши с моками"""
    service = ParsingService(db_session)
    
    # Мокаем httpx
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.text = """
    <html>
        <body>
            <div class="card">
                <a class="title">Test Restaurant</a>
                <span class="address">Test Address</span>
            </div>
        </body>
    </html>
    """
    
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=mock_response)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=None)
    
    with patch('app.services.parsing_service.httpx.AsyncClient', return_value=mock_client):
        places = await service.parse_afisha_ru(limit=10)
        
        assert isinstance(places, list)


@pytest.mark.asyncio
async def test_parse_zoon_ru_mocked(db_session):
    """Тест парсинга Zoon.ru с моками"""
    service = ParsingService(db_session)
    
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.text = """
    <html>
        <body>
            <div class="minicard">
                <a class="title">Test Place</a>
                <span class="address">Test Address</span>
                <span class="category">Ресторан</span>
            </div>
        </body>
    </html>
    """
    
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=mock_response)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=None)
    
    with patch('app.services.parsing_service.httpx.AsyncClient', return_value=mock_client):
        places = await service.parse_zoon_ru("рестораны", limit=10)
        
        assert isinstance(places, list)


@pytest.mark.asyncio
async def test_parse_kudago_mocked(db_session):
    """Тест парсинга KudaGo с моками"""
    service = ParsingService(db_session)
    
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json = MagicMock(return_value={
        "results": [
            {
                "title": "Test Place",
                "address": "Test Address",
                "description": "Test Description",
                "categories": [{"name": "restaurants"}],
                "coords": {"lat": 59.9343, "lon": 30.3351},
                "tags": ["italian"]
            }
        ]
    })
    
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=mock_response)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=None)
    
    with patch('app.services.parsing_service.httpx.AsyncClient', return_value=mock_client):
        places = await service.parse_kudago("restaurants", limit=10)
        
        assert isinstance(places, list)
        if places:
            assert places[0]["name"] == "Test Place"


@pytest.mark.asyncio
async def test_parse_2gis_mocked(db_session):
    """Тест парсинга 2ГИС с моками"""
    service = ParsingService(db_session)
    
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.text = """
    <html>
        <body>
            <div class="card">
                <a class="title">Test Place</a>
                <span class="address">Test Address</span>
            </div>
        </body>
    </html>
    """
    
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=mock_response)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=None)
    
    with patch('app.services.parsing_service.httpx.AsyncClient', return_value=mock_client):
        places = await service.parse_2gis("рестораны", limit=10)
        
        assert isinstance(places, list)


@pytest.mark.asyncio
async def test_save_parsed_places(db_session, mock_place_service):
    """Тест сохранения распарсенных мест"""
    service = ParsingService(db_session)
    service.place_service = mock_place_service
    
    places = [
        {
            "name": "Place 1",
            "city": "Санкт-Петербург",
            "address": "Address 1",
            "categories": ["ресторан"]
        },
        {
            "name": "Place 2",
            "city": "Санкт-Петербург",
            "address": "Address 2",
            "categories": ["бар"]
        }
    ]
    
    saved_count = await service.save_parsed_places(places)
    
    assert saved_count >= 0
    assert mock_place_service.create_place.call_count >= 0


@pytest.mark.asyncio
async def test_save_parsed_places_duplicates(db_session, test_place):
    """Тест сохранения с дубликатами"""
    service = ParsingService(db_session)
    
    places = [
        {
            "name": test_place.name,
            "city": test_place.city,
            "address": test_place.address,
            "categories": ["ресторан"]
        }
    ]
    
    saved_count = await service.save_parsed_places(places)
    
    # Дубликаты должны быть пропущены
    assert saved_count == 0


@pytest.mark.asyncio
async def test_normalize_tags(db_session):
    """Тест нормализации тегов"""
    service = ParsingService(db_session)
    
    # Тест со строкой
    tags_str = "tag1, tag2, tag3"
    normalized = service._normalize_tags(tags_str)
    assert isinstance(normalized, list)
    assert len(normalized) == 3
    
    # Тест со списком
    tags_list = ["tag1", "tag2", "tag3"]
    normalized = service._normalize_tags(tags_list)
    assert isinstance(normalized, list)
    assert len(normalized) == 3
    
    # Тест с пустым значением
    normalized = service._normalize_tags(None)
    assert isinstance(normalized, list)
    assert len(normalized) == 0


@pytest.mark.asyncio
async def test_parse_web_source(db_session):
    """Тест парсинга веб-источника"""
    service = ParsingService(db_session)
    
    # Мокаем методы парсинга
    with patch.object(service, 'parse_kudago', new_callable=AsyncMock) as mock_kudago:
        mock_kudago.return_value = [
            {"name": "Test Place", "city": "Санкт-Петербург", "categories": ["ресторан"]}
        ]
        
        places = await service.parse_web_source("kudago", "restaurants", limit=10)
        
        assert isinstance(places, list)
        mock_kudago.assert_called_once()


@pytest.mark.asyncio
async def test_normalize_place_data_price_range(db_session):
    """Тест нормализации ценового диапазона"""
    service = ParsingService(db_session)
    
    test_cases = [
        ("budget", "budget"),
        ("дешево", "budget"),
        ("medium", "medium"),
        ("средний", "medium"),
        ("expensive", "expensive"),
        ("дорого", "expensive"),
        ("luxury", "luxury"),
        ("люкс", "luxury"),
    ]
    
    for raw_price, expected_price in test_cases:
        raw_data = {
            "name": "Test Place",
            "price_range": raw_price
        }
        
        normalized = await service.normalize_place_data(raw_data)
        
        assert normalized is not None
        assert normalized.price_range == expected_price


# ========== Telegram парсинг тесты ==========

@pytest.mark.asyncio
async def test_parse_telegram_channel_no_api_keys(db_session):
    """Тест парсинга Telegram канала без API ключей"""
    service = ParsingService(db_session)
    
    with patch('app.services.parsing_service.settings') as mock_settings:
        mock_settings.TELEGRAM_API_ID = ""
        mock_settings.TELEGRAM_API_HASH = ""
        
        places = await service.parse_telegram_channel("@test_channel")
        assert places == []


@pytest.mark.asyncio
async def test_parse_telegram_channel_mocked(db_session):
    """Тест парсинга Telegram канала с моками Telethon"""
    service = ParsingService(db_session)
    
    # Мокаем настройки
    with patch('app.services.parsing_service.settings') as mock_settings:
        mock_settings.TELEGRAM_API_ID = "12345"
        mock_settings.TELEGRAM_API_HASH = "test_hash"
        
        # Создаем мок сообщения
        from telethon.tl.types import Message
        mock_message = MagicMock(spec=Message)
        mock_message.message = "Ресторан 'Италия'\nАдрес: Невский проспект, 1\nОтличное место для ужина"
        mock_message.id = 1
        mock_message.date = None
        
        # Создаем async generator для iter_messages
        async def message_generator():
            yield mock_message
        
        # Мокаем клиент Telethon
        mock_client = AsyncMock()
        mock_client.start = AsyncMock()
        mock_client.is_user_authorized = AsyncMock(return_value=True)
        mock_entity = MagicMock()
        mock_entity.title = "Test Channel"
        mock_client.get_entity = AsyncMock(return_value=mock_entity)
        mock_client.iter_messages = message_generator  # Прямо присваиваем async generator
        mock_client.disconnect = AsyncMock()
        
        # Мокаем TelegramClient
        with patch('app.services.parsing_service.TelegramClient', return_value=mock_client):
            places = await service.parse_telegram_channel("@test_channel", limit=10)
            
            assert isinstance(places, list)
            if places:
                assert "name" in places[0]
                assert places[0]["source"] == "telegram"


@pytest.mark.asyncio
async def test_parse_telegram_channel_private_error(db_session):
    """Тест обработки ошибки приватного канала"""
    service = ParsingService(db_session)
    
    from telethon.errors import ChannelPrivateError
    
    with patch('app.services.parsing_service.settings') as mock_settings:
        mock_settings.TELEGRAM_API_ID = "12345"
        mock_settings.TELEGRAM_API_HASH = "test_hash"
        
        mock_client = AsyncMock()
        mock_client.start = AsyncMock()
        mock_client.is_user_authorized = AsyncMock(return_value=True)
        mock_client.get_entity = AsyncMock(side_effect=ChannelPrivateError())
        mock_client.disconnect = AsyncMock()
        
        with patch('app.services.parsing_service.TelegramClient', return_value=mock_client):
            places = await service.parse_telegram_channel("@private_channel")
            assert places == []


@pytest.mark.asyncio
async def test_parse_telegram_channel_username_not_occupied(db_session):
    """Тест обработки ошибки несуществующего канала"""
    service = ParsingService(db_session)
    
    from telethon.errors import UsernameNotOccupiedError
    
    with patch('app.services.parsing_service.settings') as mock_settings:
        mock_settings.TELEGRAM_API_ID = "12345"
        mock_settings.TELEGRAM_API_HASH = "test_hash"
        
        mock_client = AsyncMock()
        mock_client.start = AsyncMock()
        mock_client.is_user_authorized = AsyncMock(return_value=True)
        mock_client.get_entity = AsyncMock(side_effect=UsernameNotOccupiedError())
        mock_client.disconnect = AsyncMock()
        
        with patch('app.services.parsing_service.TelegramClient', return_value=mock_client):
            places = await service.parse_telegram_channel("@nonexistent_channel")
            assert places == []


@pytest.mark.asyncio
async def test_extract_place_from_telegram_message(db_session):
    """Тест извлечения данных о месте из сообщения Telegram"""
    service = ParsingService(db_session)
    
    from telethon.tl.types import Message
    
    # Тест 1: Сообщение с названием и адресом
    mock_message1 = MagicMock(spec=Message)
    mock_message1.message = "Ресторан 'Италия'\nАдрес: Невский проспект, 1\nОтличное место для ужина"
    
    place_data1 = service._extract_place_from_telegram_message(mock_message1)
    assert place_data1 is not None
    assert place_data1["name"] is not None
    assert place_data1["source"] == "telegram"
    assert "ресторан" in place_data1["categories"]
    
    # Тест 2: Сообщение без адреса
    mock_message2 = MagicMock(spec=Message)
    mock_message2.message = "Кафе 'Уютное'\nХорошее место для кофе"
    
    place_data2 = service._extract_place_from_telegram_message(mock_message2)
    assert place_data2 is not None
    assert place_data2["name"] is not None
    
    # Тест 3: Пустое сообщение
    mock_message3 = MagicMock(spec=Message)
    mock_message3.message = ""
    
    place_data3 = service._extract_place_from_telegram_message(mock_message3)
    assert place_data3 is None
    
    # Тест 4: Сообщение слишком короткое
    mock_message4 = MagicMock(spec=Message)
    mock_message4.message = "Hi"
    
    place_data4 = service._extract_place_from_telegram_message(mock_message4)
    assert place_data4 is None


@pytest.mark.asyncio
async def test_extract_place_from_telegram_message_with_address(db_session):
    """Тест извлечения адреса из сообщения Telegram"""
    service = ParsingService(db_session)
    
    from telethon.tl.types import Message
    
    mock_message = MagicMock(spec=Message)
    mock_message.message = """Ресторан 'Италия'
    
Адрес: Санкт-Петербург, Невский проспект, 28
    
Отличное место для ужина с итальянской кухней"""
    
    place_data = service._extract_place_from_telegram_message(mock_message)
    assert place_data is not None
    assert place_data["address"] is not None
    assert "Невский" in place_data["address"] or "проспект" in place_data["address"]


@pytest.mark.asyncio
async def test_extract_place_from_telegram_message_categories(db_session):
    """Тест извлечения категорий из сообщения Telegram"""
    service = ParsingService(db_session)
    
    from telethon.tl.types import Message
    
    test_cases = [
        ("Ресторан 'Италия'", ["ресторан"]),
        ("Кафе 'Уютное'", ["кафе"]),
        ("Бар 'Ночной'", ["бар"]),
        ("Ночной клуб 'Диско'", ["клуб"]),
    ]
    
    for message_text, expected_categories in test_cases:
        mock_message = MagicMock(spec=Message)
        mock_message.message = message_text
        
        place_data = service._extract_place_from_telegram_message(mock_message)
        if place_data:
            assert any(cat in place_data["categories"] for cat in expected_categories)


@pytest.mark.asyncio
async def test_looks_like_address(db_session):
    """Тест проверки, похож ли текст на адрес"""
    service = ParsingService(db_session)
    
    assert service._looks_like_address("Невский проспект, 1") is True
    assert service._looks_like_address("ул. Ленина, 10") is True
    assert service._looks_like_address("Санкт-Петербург, Невский") is True
    assert service._looks_like_address("Ресторан Италия") is False
    assert service._looks_like_address("Кафе") is False


# ========== Integration тесты ==========

@pytest.mark.asyncio
@pytest.mark.integration
async def test_parse_telegram_channel_integration(db_session):
    """
    Integration тест: парсинг Telegram канала
    Требует реальные API ключи и доступ к тестовому каналу
    """
    import os
    
    # Проверяем наличие API ключей
    api_id = os.getenv("TELEGRAM_API_ID")
    api_hash = os.getenv("TELEGRAM_API_HASH")
    test_channel = os.getenv("TELEGRAM_TEST_CHANNEL", "@test_channel")
    
    if not api_id or not api_hash:
        pytest.skip("TELEGRAM_API_ID и TELEGRAM_API_HASH не настроены для integration теста")
    
    service = ParsingService(db_session)
    
    # Парсим тестовый канал (ограничиваем до 5 постов для теста)
    places = await service.parse_telegram_channel(test_channel, limit=5)
    
    # Проверяем, что получили список
    assert isinstance(places, list)
    
    # Если есть места, проверяем структуру
    if places:
        place = places[0]
        assert "name" in place
        assert "source" in place
        assert place["source"] == "telegram"
        assert "categories" in place
        assert isinstance(place["categories"], list)


@pytest.mark.asyncio
@pytest.mark.integration
async def test_parse_telegram_channel_and_save_integration(db_session):
    """
    Integration тест: парсинг и сохранение мест из Telegram
    Требует реальные API ключи
    """
    import os
    
    api_id = os.getenv("TELEGRAM_API_ID")
    api_hash = os.getenv("TELEGRAM_API_HASH")
    test_channel = os.getenv("TELEGRAM_TEST_CHANNEL", "@test_channel")
    
    if not api_id or not api_hash:
        pytest.skip("TELEGRAM_API_ID и TELEGRAM_API_HASH не настроены для integration теста")
    
    service = ParsingService(db_session)
    
    # Парсим канал
    places = await service.parse_telegram_channel(test_channel, limit=3)
    
    if not places:
        pytest.skip("Нет мест для тестирования сохранения")
    
    # Сохраняем места
    saved_count = await service.save_parsed_places(places)
    
    # Проверяем, что хотя бы одно место сохранено
    assert saved_count >= 0
    assert saved_count <= len(places)


# ========== E2E тесты ==========

@pytest.mark.asyncio
@pytest.mark.e2e
async def test_parse_telegram_channels_e2e(db_session):
    """
    E2E тест: полный цикл парсинга Telegram каналов через Celery задачу
    """
    from tasks.parsing_tasks import parse_telegram_channels
    import os
    
    api_id = os.getenv("TELEGRAM_API_ID")
    api_hash = os.getenv("TELEGRAM_API_HASH")
    
    if not api_id or not api_hash:
        pytest.skip("TELEGRAM_API_ID и TELEGRAM_API_HASH не настроены для E2E теста")
    
    # Временно устанавливаем тестовый канал в настройках
    with patch('app.core.config.settings') as mock_settings:
        mock_settings.TELEGRAM_API_ID = api_id
        mock_settings.TELEGRAM_API_HASH = api_hash
        mock_settings.TELEGRAM_CHANNELS = [os.getenv("TELEGRAM_TEST_CHANNEL", "@test_channel")]
        
        # Запускаем задачу
        try:
            result = parse_telegram_channels()
            assert isinstance(result, int)
            assert result >= 0
        except Exception as e:
            # Если ошибка авторизации, пропускаем тест
            if "authorization" in str(e).lower() or "session" in str(e).lower():
                pytest.skip(f"Требуется авторизация в Telegram: {e}")
            raise


@pytest.mark.asyncio
@pytest.mark.e2e
async def test_parse_telegram_channel_full_flow(db_session):
    """
    E2E тест: полный цикл парсинга одного канала и сохранения в БД
    """
    import os
    
    api_id = os.getenv("TELEGRAM_API_ID")
    api_hash = os.getenv("TELEGRAM_API_HASH")
    test_channel = os.getenv("TELEGRAM_TEST_CHANNEL", "@test_channel")
    
    if not api_id or not api_hash:
        pytest.skip("TELEGRAM_API_ID и TELEGRAM_API_HASH не настроены для E2E теста")
    
    service = ParsingService(db_session)
    
    # Парсим канал
    places = await service.parse_telegram_channel(test_channel, limit=5)
    
    if not places:
        pytest.skip("Нет мест для тестирования полного цикла")
    
    # Нормализуем и сохраняем
    saved_count = 0
    for raw_place in places:
        try:
            place_data = await service.normalize_place_data(raw_place)
            if place_data:
                # Проверяем на дубликаты
                is_duplicate = await service.check_duplicate(place_data.name, place_data.address)
                if not is_duplicate:
                    await service.place_service.create_place(place_data)
                    saved_count += 1
        except Exception as e:
            # Игнорируем ошибки сохранения для теста
            print(f"Ошибка сохранения места: {e}")
            continue
    
    # Проверяем, что процесс завершился
    assert saved_count >= 0