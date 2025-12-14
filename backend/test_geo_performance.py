"""
Скрипт для тестирования производительности геопоиска
"""
import asyncio
import time
import os
import sys

# Добавляем путь к приложению
sys.path.insert(0, os.path.dirname(__file__))

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from app.services.place_service import PlaceService
from app.schemas.place import PlaceCreate, PlaceNearbySearch
from app.core.database import Base
import random

# URL тестовой БД
TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://postgres:postgres@localhost:5432/recommendations_db"
)

async def setup_database():
    """Создание таблиц и применение миграций"""
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    
    # Создаем таблицы
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    return engine

async def create_test_places(session: AsyncSession, count: int = 1000):
    """Создание тестовых мест с координатами"""
    service = PlaceService(session)
    
    # Центр: Эрмитаж, Санкт-Петербург
    center_lat, center_lng = 59.9398, 30.3146
    
    # Генерируем случайные координаты
    random.seed(42)
    
    print(f"Создание {count} тестовых мест...")
    created_count = 0
    
    for i in range(count):
        # Генерируем координаты в радиусе ~5 км
        offset_lat = random.uniform(-0.05, 0.05)
        offset_lng = random.uniform(-0.05, 0.05)
        
        # Используем словарь напрямую, так как PlaceCreate валидирует и преобразует в GeoPoint
        from app.schemas.place import GeoPoint
        place = PlaceCreate(
            name=f"Тестовое место {i}",
            city="Санкт-Петербург",
            geo_point=GeoPoint(
                lat=center_lat + offset_lat,
                lng=center_lng + offset_lng
            ),
            categories=["тест"]
        )
        
        try:
            await service.create_place(place)
            created_count += 1
            if (i + 1) % 100 == 0:
                print(f"  Создано {i + 1}/{count} мест...")
        except Exception as e:
            print(f"  Ошибка при создании места {i}: {e}")
    
    await session.commit()
    print(f"[OK] Создано {created_count} мест")
    return created_count

async def test_performance(session: AsyncSession, iterations: int = 5):
    """Тестирование производительности поиска"""
    service = PlaceService(session)
    
    # Центр поиска
    center_lat, center_lng = 59.9398, 30.3146
    
    search_params = PlaceNearbySearch(
        lat=center_lat,
        lng=center_lng,
        radius=3000,  # 3 км
        limit=100
    )
    
    print(f"\nТестирование производительности ({iterations} итераций)...")
    times = []
    
    for i in range(iterations):
        start_time = time.time()
        places = await service.search_nearby(search_params)
        elapsed = (time.time() - start_time) * 1000  # в миллисекундах
        times.append(elapsed)
        
        print(f"  Итерация {i + 1}: {elapsed:.2f}ms, найдено мест: {len(places)}")
    
    avg_time = sum(times) / len(times)
    min_time = min(times)
    max_time = max(times)
    
    print(f"\nРезультаты производительности:")
    print(f"  Среднее время: {avg_time:.2f}ms")
    print(f"  Минимальное: {min_time:.2f}ms")
    print(f"  Максимальное: {max_time:.2f}ms")
    print(f"  Требование: < 200ms")
    
    if avg_time < 200:
        print(f"  [PASS] ТЕСТ ПРОЙДЕН: среднее время {avg_time:.2f}ms < 200ms")
    else:
        print(f"  [FAIL] ТЕСТ НЕ ПРОЙДЕН: среднее время {avg_time:.2f}ms >= 200ms")
    
    return avg_time < 200

async def main():
    """Основная функция"""
    print("=" * 60)
    print("Тестирование производительности геопоиска")
    print("=" * 60)
    
    engine = await setup_database()
    SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    
    async with SessionLocal() as session:
        # Проверяем, сколько мест уже есть в БД
        from app.models.place import Place
        from sqlalchemy import select, func
        
        result = await session.execute(select(func.count(Place.id)).where(Place.is_active == True))
        existing_count = result.scalar() or 0
        
        print(f"\nТекущее количество мест в БД: {existing_count}")
        
        # Если мест меньше 1000, создаем дополнительные
        if existing_count < 1000:
            needed = 1000 - existing_count
            await create_test_places(session, needed)
        else:
            print(f"[OK] В БД уже достаточно мест ({existing_count})")
        
        # Тестируем производительность
        passed = await test_performance(session, iterations=5)
        
        if passed:
            print("\n[PASS] Все тесты производительности пройдены!")
            return 0
        else:
            print("\n[FAIL] Тесты производительности не пройдены!")
            return 1

if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)

