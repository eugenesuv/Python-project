# Настройка тестовой базы данных

## Проблема

Модели используют PostgreSQL-специфичные типы:
- `PG_ARRAY(String)` для массивов (categories, tags, photos)
- `Vector` для эмбеддингов (pgvector)

SQLite не поддерживает эти типы, поэтому для тестов **требуется PostgreSQL**.

## Решение

### Вариант 1: Использовать существующую PostgreSQL БД (рекомендуется)

Создайте тестовую БД:

```sql
CREATE DATABASE test_recommendations_db;
```

Затем установите переменную окружения:

```powershell
$env:TEST_DATABASE_URL = "postgresql+asyncpg://postgres:postgres@localhost:5432/test_recommendations_db"
```

### Вариант 2: Использовать Docker PostgreSQL

```powershell
docker run -d --name test-postgres -e POSTGRES_PASSWORD=postgres -p 5433:5432 postgres:15
$env:TEST_DATABASE_URL = "postgresql+asyncpg://postgres:postgres@localhost:5433/test_recommendations_db"
```

### Вариант 3: Использовать ту же БД что и для разработки

Если у вас уже есть рабочая БД, можно использовать её для тестов (но лучше отдельную):

```powershell
$env:TEST_DATABASE_URL = "postgresql+asyncpg://postgres:postgres@localhost:5432/recommendations_db"
```

## Запуск тестов

После настройки БД:

```powershell
cd backend
py -m pytest tests/ -v
```

## Примечание

Если PostgreSQL недоступен, можно модифицировать тесты для использования моков БД вместо реальной БД, но это требует больше работы.




