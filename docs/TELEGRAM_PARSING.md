# Руководство по парсингу Telegram каналов

## Описание

Реализован полноценный парсинг Telegram каналов через Telethon для автоматического сбора информации о местах.

## Настройка

### 1. Получение API ключей Telegram

1. Перейдите на https://my.telegram.org/apps
2. Войдите с помощью вашего номера телефона
3. Создайте новое приложение
4. Скопируйте `api_id` и `api_hash`

### 2. Настройка переменных окружения

Добавьте в файл `.env`:

```env
TELEGRAM_API_ID=your_api_id
TELEGRAM_API_HASH=your_api_hash
TELEGRAM_CHANNELS=@spb_places,@restaurants_spb
```

Или установите через переменные окружения:

```bash
export TELEGRAM_API_ID=your_api_id
export TELEGRAM_API_HASH=your_api_hash
export TELEGRAM_CHANNELS=@spb_places,@restaurants_spb
```

### 3. Первая авторизация

При первом запуске потребуется авторизация в Telegram:

```python
from telethon import TelegramClient

api_id = "your_api_id"
api_hash = "your_api_hash"

client = TelegramClient('session_name', api_id, api_hash)
client.start()
# Введите код подтверждения из Telegram
```

После первой авторизации сессия сохранится в файл `telegram_session_*` и повторная авторизация не потребуется.

## Использование

### Парсинг одного канала

```python
from app.services.parsing_service import ParsingService
from app.core.database import AsyncSessionLocal

async def parse_channel():
    async with AsyncSessionLocal() as db:
        service = ParsingService(db)
        places = await service.parse_telegram_channel("@spb_places", limit=100)
        saved = await service.save_parsed_places(places)
        print(f"Сохранено {saved} мест")

# Запуск
import asyncio
asyncio.run(parse_channel())
```

### Парсинг через Celery задачу

Задача автоматически использует каналы из `TELEGRAM_CHANNELS`:

```python
from tasks.parsing_tasks import parse_telegram_channels

# Запуск задачи
result = parse_telegram_channels()
print(f"Сохранено {result} мест")
```

### Настройка расписания (Celery Beat)

В `tasks/beat_schedule.py` можно добавить:

```python
from celery.schedules import crontab

beat_schedule = {
    'parse-telegram-channels': {
        'task': 'parse_telegram_channels',
        'schedule': crontab(hour=2, minute=0),  # Каждый день в 2:00
    },
}
```

## Извлечение данных

Парсер автоматически извлекает из постов Telegram:

- **Название места** - из первой строки или кавычек
- **Адрес** - по паттернам "Адрес:", стандартным форматам адресов
- **Категории** - по ключевым словам (ресторан, кафе, бар, клуб и т.д.)
- **Описание** - весь текст поста

### Примеры форматов постов

**Формат 1:**
```
Ресторан 'Италия'
Адрес: Невский проспект, 1
Отличное место для ужина
```

**Формат 2:**
```
Кафе "Уютное"
Санкт-Петербург, ул. Ленина, 10
Хорошее место для кофе
```

## Обработка ошибок

Парсер обрабатывает следующие ошибки:

- **ChannelPrivateError** - канал приватный или недоступен
- **UsernameNotOccupiedError** - канал не найден
- **FloodWaitError** - превышен лимит запросов (автоматическое ожидание)
- Отсутствие API ключей
- Отсутствие авторизации

## Тестирование

### Unit-тесты

```bash
pytest tests/test_parsing_service.py::test_parse_telegram_channel_mocked -v
```

### Integration-тесты

Требуют реальные API ключи:

```bash
export TELEGRAM_API_ID=your_api_id
export TELEGRAM_API_HASH=your_api_hash
export TELEGRAM_TEST_CHANNEL=@test_channel

pytest tests/test_parsing_service.py::test_parse_telegram_channel_integration -v -m integration
```

### E2E-тесты

```bash
pytest tests/test_parsing_service.py::test_parse_telegram_channels_e2e -v -m e2e
```

## Критерии готовности

✅ Парсинг минимум 1 канала работает  
✅ Данные нормализуются и сохраняются в БД  
✅ Обработка ошибок (канал недоступен, нет прав)  
✅ Unit-тесты с моками  
✅ Integration-тесты  
✅ E2E-тесты  

## Структура кода

- `backend/app/services/parsing_service.py` - метод `parse_telegram_channel`
- `backend/app/core/config.py` - настройки `TELEGRAM_CHANNELS`
- `backend/tasks/parsing_tasks.py` - Celery задача `parse_telegram_channels`
- `backend/tests/test_parsing_service.py` - тесты

## Примечания

- Сессии Telethon сохраняются в файлы `telegram_session_*` в текущей директории
- Рекомендуется ограничивать количество постов для парсинга (параметр `limit`)
- При частом парсинге может возникнуть FloodWait - парсер автоматически ждет нужное время
