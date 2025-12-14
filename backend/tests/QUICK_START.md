# Быстрый старт тестов

## Проблема: "Python" без версии

Если `python --version` показывает только "Python", используйте `py` launcher:

```powershell
# Вместо python используйте py
py --version
py -m pytest tests/ -v
```

## Проблема: SQLite не поддерживает ARRAY

Модели используют PostgreSQL ARRAY, поэтому для тестов **нужна PostgreSQL БД**.

### Быстрое решение: Использовать существующую БД

Если у вас уже есть рабочая БД, используйте её для тестов:

```powershell
# Установите переменную окружения
$env:TEST_DATABASE_URL = "postgresql+asyncpg://postgres:postgres@localhost:5432/recommendations_db"

# Запустите тесты
cd backend
py -m pytest tests/ -v
```

### Создание тестовой БД

Если хотите отдельную тестовую БД:

```sql
-- В psql или pgAdmin
CREATE DATABASE test_recommendations_db;
```

Затем:

```powershell
$env:TEST_DATABASE_URL = "postgresql+asyncpg://postgres:postgres@localhost:5432/test_recommendations_db"
cd backend
py -m pytest tests/ -v
```

## Установка зависимостей

```powershell
cd backend
py -m pip install -r requirements.txt
```

## Запуск тестов

```powershell
# Все тесты
py -m pytest tests/ -v

# Конкретный файл
py -m pytest tests/test_recommendation_service.py -v

# Конкретный тест
py -m pytest tests/test_recommendation_service.py::test_calculate_bayesian_rating -v

# С покрытием
py -m pytest tests/ --cov=app --cov-report=html
```

## Альтернатива: Моки БД

Если PostgreSQL недоступен, можно модифицировать тесты для использования моков вместо реальной БД, но это требует изменений в тестах.




