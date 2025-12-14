# Тесты

## Структура тестов

```
tests/
├── __init__.py
├── conftest.py              # Фикстуры для всех тестов
├── test_chat_service.py     # Unit-тесты для ChatService
├── test_place_service.py    # Unit-тесты для PlaceService
├── test_review_service.py   # Unit-тесты для ReviewService
├── test_recommendation_service.py  # Unit-тесты для RecommendationService
├── test_api_auth.py         # Integration-тесты для API авторизации
├── test_api_places.py       # Integration-тесты для API мест
├── test_api_reviews.py      # Integration-тесты для API отзывов
├── test_api_chat.py         # Integration-тесты для API чата
├── test_parsing_service.py  # E2E тесты для парсинга
└── fixtures/                # Тестовые данные
```

## Установка зависимостей

```bash
pip install -r requirements.txt
```

## Запуск тестов

### Все тесты
```bash
pytest backend/tests/
```

### С покрытием кода
```bash
pytest backend/tests/ --cov=app --cov-report=term-missing --cov-report=html
```

### Конкретный файл тестов
```bash
pytest backend/tests/test_chat_service.py
```

### Конкретный тест
```bash
pytest backend/tests/test_chat_service.py::test_process_chat_message_new_conversation
```

### Только unit-тесты
```bash
pytest backend/tests/test_*_service.py
```

### Только integration-тесты
```bash
pytest backend/tests/test_api_*.py
```

### Только E2E тесты
```bash
pytest backend/tests/test_parsing_service.py
```

## Проверка покрытия

Минимальное покрытие установлено на 70%. Для проверки:

```bash
pytest backend/tests/ --cov=app --cov-fail-under=70
```

Отчет в HTML будет сохранен в `htmlcov/index.html`.

## Использование скрипта

```bash
python backend/run_tests.py
```

## Фикстуры

Все фикстуры определены в `conftest.py`:

- `db_session` - тестовая сессия БД
- `client` - тестовый клиент FastAPI
- `test_user` - тестовый пользователь
- `test_admin` - тестовый админ
- `test_place` - тестовое место
- `test_review` - тестовый отзыв
- `auth_headers` - заголовки авторизации
- `mock_llm_service` - мок LLMService
- `mock_embedding_service` - мок EmbeddingService

## Примечания

- Тесты используют in-memory SQLite базу данных
- Все внешние зависимости (LLM, внешние API) замокированы
- Тесты автоматически создают и удаляют тестовые данные




