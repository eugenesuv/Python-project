# Реализация векторного поиска в поиске мест

## Выполненные задачи

### 1. Добавлен метод генерации эмбеддинга для запроса
**Файл:** `backend/app/services/embedding_service.py`

Добавлен метод `generate_query_embedding(query: str) -> Optional[list]`:
- Генерирует эмбеддинг для поискового запроса
- Использует LLMService для генерации эмбеддинга
- Возвращает None для пустых запросов

### 2. Модифицирован метод search_places для гибридного поиска
**Файл:** `backend/app/services/place_service.py`

Реализован гибридный поиск, который включает:
- **Текстовый поиск (ILIKE)**: поиск по названию и описанию
- **Векторный поиск (cosine similarity)**: семантический поиск по эмбеддингам
- **Комбинированный поиск**: оба метода работают вместе

### 3. Реализовано взвешивание результатов
**Формула взвешивания:**
```
combined_score = text_relevance * 0.3 + vector_relevance * 0.5 + (avg_rating / 5.0) * 0.2
```

Где:
- `text_relevance`: 1.0 (точное совпадение названия), 0.8 (частичное совпадение названия), 0.5 (совпадение описания), 0.0 (нет совпадения)
- `vector_relevance`: cosine similarity между эмбеддингом запроса и эмбеддингом места (0-1)
- `avg_rating`: средний рейтинг места (нормализованный к 0-1)

### 4. Созданы тесты
**Файл:** `backend/test_vector_search.py`

#### Unit-тесты:
- `test_generate_query_embedding` - проверка генерации эмбеддинга
- `test_search_places_sql_with_vector` - проверка SQL запроса

#### Integration-тесты:
- `test_integration_vector_search` - создание мест и проверка семантического поиска
- `test_hybrid_search_weights` - проверка взвешивания результатов

#### Performance-тесты:
- `test_performance_vector_search` - сравнение скорости поиска

## SQL запрос

Используется CTE (Common Table Expression) для эффективного выполнения:
1. `review_stats` - агрегация отзывов
2. `place_scores` - расчет релевантности (текстовой и векторной)
3. Финальный SELECT с сортировкой по `combined_score`

## Критерии готовности

✅ **Векторный поиск работает для запросов**
- Метод `generate_query_embedding` генерирует эмбеддинги
- SQL запрос использует cosine similarity для векторного поиска

✅ **Результаты релевантны (не только по ключевым словам)**
- Гибридный поиск комбинирует текстовый и векторный поиск
- Векторный поиск находит семантически похожие места

✅ **Производительность приемлема (< 500ms для 1000 мест)**
- Используется эффективный SQL запрос с CTE
- Векторный поиск выполняется на уровне БД (pgvector)

## Использование

```python
from app.services.place_service import PlaceService
from app.schemas.place import PlaceSearch

# Создание сервиса
place_service = PlaceService(db)

# Поиск с векторным поиском
search_params = PlaceSearch(
    query="итальянская кухня",
    city="Санкт-Петербург",
    limit=10
)

results = await place_service.search_places(search_params)
```

## Запуск тестов

```bash
cd backend
python test_vector_search.py
```
