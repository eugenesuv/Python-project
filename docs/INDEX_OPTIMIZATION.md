# Оптимизация индексов БД - Задача 2.2

## Описание

Добавлены недостающие индексы для ускорения запросов к таблице `places`.

## Добавленные индексы

### 1. GIN индексы на массивы
- `ix_places_categories_gin` - GIN индекс на поле `categories` (массив)
- `ix_places_tags_gin` - GIN индекс на поле `tags` (массив)

Эти индексы используются для операторов:
- `&&` (пересечение массивов) - `categories && ARRAY['бар', 'ресторан']`
- `@>` (содержит) - `categories @> ARRAY['бар']`
- `<@` (содержится в) - `ARRAY['бар'] <@ categories`

### 2. Индексы на часто используемые фильтры
- `ix_places_price_range` - индекс на `price_range` (частичный, только для NOT NULL)
- `ix_places_is_active` - индекс на `is_active`

### 3. Составные индексы для сложных запросов
- `ix_places_is_active_city` - составной индекс на `(is_active, city)`
  - Используется для: `WHERE is_active = true AND city = '...'`
  
- `ix_places_is_active_city_price` - составной индекс на `(is_active, city, price_range)`
  - Используется для: `WHERE is_active = true AND city = '...' AND price_range = '...'`

### 4. Дополнительные индексы
- `ix_places_created_at` - индекс на `created_at` (для сортировки)

## Применение миграции

### Через Docker:
```bash
docker-compose exec backend alembic upgrade head
```

### Локально:
```bash
cd backend
python -m alembic upgrade head
```

## Тестирование

### 1. Анализ запросов (EXPLAIN ANALYZE)

Проверяет использование индексов и время выполнения запросов:

```bash
# Через Docker
docker-compose exec backend python scripts/analyze_query_performance.py

# Локально
cd backend
python scripts/analyze_query_performance.py
```

### 2. Performance-тест

Измеряет время выполнения запросов (10 итераций на запрос):

```bash
# Через Docker
docker-compose exec backend python scripts/performance_test.py

# Локально
cd backend
python scripts/performance_test.py
```

### 3. Load-тест

Проверяет производительность под нагрузкой (100 запросов с разными уровнями параллелизма):

```bash
# Через Docker
docker-compose exec backend python scripts/load_test.py

# Локально
cd backend
python scripts/load_test.py
```

### 4. Полное тестирование

Запускает все тесты последовательно:

```bash
# Через Docker
docker-compose exec backend python scripts/apply_indexes_and_test.py

# Локально
cd backend
python scripts/apply_indexes_and_test.py
```

## Критерии готовности

✅ **Все частые запросы используют индексы**
- Проверяется через EXPLAIN ANALYZE
- Типы узлов: Index Scan, Index Only Scan, Bitmap Index Scan

✅ **Время выполнения запросов < 100ms для 90% запросов**
- Проверяется через performance-тест и load-тест
- Используется метрика P90 (90-й перцентиль)

## Проверка индексов в БД

### Просмотр всех индексов на таблице places:
```sql
SELECT 
    indexname, 
    indexdef 
FROM pg_indexes 
WHERE tablename = 'places'
ORDER BY indexname;
```

### Проверка использования индексов:
```sql
EXPLAIN ANALYZE
SELECT * FROM places 
WHERE is_active = true AND city = 'Санкт-Петербург';
```

### Статистика использования индексов:
```sql
SELECT 
    schemaname,
    tablename,
    indexname,
    idx_scan as index_scans,
    idx_tup_read as tuples_read,
    idx_tup_fetch as tuples_fetched
FROM pg_stat_user_indexes
WHERE tablename = 'places'
ORDER BY idx_scan DESC;
```

## Откат миграции

Если нужно откатить миграцию:

```bash
# Через Docker
docker-compose exec backend alembic downgrade -1

# Локально
cd backend
python -m alembic downgrade -1
```

## Файлы

- **Миграция**: `backend/alembic/versions/a1b2c3d4e5f6_add_performance_indexes.py`
- **Анализ запросов**: `backend/scripts/analyze_query_performance.py`
- **Performance-тест**: `backend/scripts/performance_test.py`
- **Load-тест**: `backend/scripts/load_test.py`
- **Полное тестирование**: `backend/scripts/apply_indexes_and_test.py`

## Примечания

1. **GIN индексы** занимают больше места, но значительно ускоряют поиск по массивам
2. **Составные индексы** эффективны только если условия используются вместе
3. Индексы на `is_active` особенно важны, так как большинство запросов фильтруют только активные места
4. Частичный индекс на `price_range` (только NOT NULL) экономит место, так как NULL значения не индексируются
