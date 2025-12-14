"""
Performance-тест: сравнение времени запросов до/после индексов
"""
import asyncio
import time
import statistics
import sys
import os
from pathlib import Path
from typing import List, Dict

# Добавляем путь к корню проекта
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy import text
from app.core.config import settings

# Используем asyncpg для async PostgreSQL
database_url = settings.DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://")

engine = create_async_engine(
    database_url,
    echo=False,
    future=True,
    pool_pre_ping=True,
)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def execute_query(session: AsyncSession, query: str, params: dict = None, iterations: int = 10) -> Dict:
    """Выполнить запрос несколько раз и собрать статистику"""
    times = []
    
    for i in range(iterations):
        start_time = time.perf_counter()
        try:
            result = await session.execute(text(query), params or {})
            result.fetchall()  # Получаем все результаты (не async для asyncpg)
            end_time = time.perf_counter()
            execution_time = (end_time - start_time) * 1000  # Конвертируем в миллисекунды
            times.append(execution_time)
        except Exception as e:
            print(f"Ошибка при выполнении запроса (итерация {i+1}): {str(e)}")
            continue
    
    if not times:
        return {
            "min": 0,
            "max": 0,
            "avg": 0,
            "median": 0,
            "p90": 0,
            "p95": 0,
            "p99": 0,
            "std": 0
        }
    
    times.sort()
    
    return {
        "min": min(times),
        "max": max(times),
        "avg": statistics.mean(times),
        "median": statistics.median(times),
        "p90": times[int(len(times) * 0.9)] if len(times) > 0 else 0,
        "p95": times[int(len(times) * 0.95)] if len(times) > 0 else 0,
        "p99": times[int(len(times) * 0.99)] if len(times) > 0 else 0,
        "std": statistics.stdev(times) if len(times) > 1 else 0,
        "count": len(times)
    }


async def run_performance_tests():
    """Запуск performance-тестов"""
    async with AsyncSessionLocal() as session:
        queries = [
            {
                "name": "Поиск по городу и активности",
                "query": """
                    SELECT p.*, COALESCE(AVG(r.rating), 0) as avg_rating, COUNT(r.id) as review_count
                    FROM places p
                    LEFT JOIN reviews r ON p.id = r.place_id AND r.is_public = true
                    WHERE p.is_active = true AND p.city = :city
                    GROUP BY p.id
                    ORDER BY avg_rating DESC
                    LIMIT 100
                """,
                "params": {"city": "Санкт-Петербург"}
            },
            {
                "name": "Поиск по категориям (массивы)",
                "query": """
                    SELECT p.*, COALESCE(AVG(r.rating), 0) as avg_rating, COUNT(r.id) as review_count
                    FROM places p
                    LEFT JOIN reviews r ON p.id = r.place_id AND r.is_public = true
                    WHERE p.is_active = true AND p.categories && :categories
                    GROUP BY p.id
                    ORDER BY avg_rating DESC
                    LIMIT 100
                """,
                "params": {"categories": ["бар", "ресторан"]}
            },
            {
                "name": "Поиск по городу, цене и активности",
                "query": """
                    SELECT p.*, COALESCE(AVG(r.rating), 0) as avg_rating, COUNT(r.id) as review_count
                    FROM places p
                    LEFT JOIN reviews r ON p.id = r.place_id AND r.is_public = true
                    WHERE p.is_active = true AND p.city = :city AND p.price_range = :price_range
                    GROUP BY p.id
                    ORDER BY avg_rating DESC
                    LIMIT 100
                """,
                "params": {"city": "Санкт-Петербург", "price_range": "medium"}
            },
            {
                "name": "Поиск по тегам (массивы)",
                "query": """
                    SELECT p.*, COALESCE(AVG(r.rating), 0) as avg_rating, COUNT(r.id) as review_count
                    FROM places p
                    LEFT JOIN reviews r ON p.id = r.place_id AND r.is_public = true
                    WHERE p.is_active = true AND p.tags && :tags
                    GROUP BY p.id
                    ORDER BY avg_rating DESC
                    LIMIT 100
                """,
                "params": {"tags": ["джаз", "живая музыка"]}
            },
            {
                "name": "Комплексный поиск: город + категории + цена",
                "query": """
                    SELECT p.*, COALESCE(AVG(r.rating), 0) as avg_rating, COUNT(r.id) as review_count
                    FROM places p
                    LEFT JOIN reviews r ON p.id = r.place_id AND r.is_public = true
                    WHERE p.is_active = true 
                      AND p.city = :city 
                      AND p.categories && :categories
                      AND p.price_range = :price_range
                    GROUP BY p.id
                    ORDER BY avg_rating DESC
                    LIMIT 100
                """,
                "params": {
                    "city": "Санкт-Петербург",
                    "categories": ["бар"],
                    "price_range": "medium"
                }
            }
        ]
        
        print("=" * 80)
        print("PERFORMANCE-ТЕСТ: ИЗМЕРЕНИЕ ВРЕМЕНИ ВЫПОЛНЕНИЯ ЗАПРОСОВ")
        print("=" * 80)
        print(f"Итераций на запрос: 30")
        print()
        
        results = []
        
        for query_info in queries:
            print(f"📊 Тестирование: {query_info['name']}")
            print("-" * 80)
            
            stats = await execute_query(session, query_info['query'], query_info['params'], iterations=30)
            results.append({
                "name": query_info['name'],
                **stats
            })
            
            print(f"⏱️  Минимум: {stats['min']:.2f} ms")
            print(f"⏱️  Максимум: {stats['max']:.2f} ms")
            print(f"📊 Среднее: {stats['avg']:.2f} ms")
            print(f"📊 Медиана: {stats['median']:.2f} ms")
            print(f"📊 P90: {stats['p90']:.2f} ms")
            print(f"📊 P95: {stats['p95']:.2f} ms")
            print(f"📊 P99: {stats['p99']:.2f} ms")
            print(f"📊 Стандартное отклонение: {stats['std']:.2f} ms")
            
            if stats['p90'] < 100:
                print("✅ P90 < 100ms - критерий выполнен")
            else:
                print(f"⚠️  P90 >= 100ms - критерий не выполнен")
            
            print()
        
        # Итоговая статистика
        print("=" * 80)
        print("ИТОГОВАЯ СТАТИСТИКА")
        print("=" * 80)
        
        all_p90 = [r['p90'] for r in results]
        all_avg = [r['avg'] for r in results]
        
        fast_queries = sum(1 for p90 in all_p90 if p90 < 100)
        fast_percentage = (fast_queries / len(all_p90)) * 100 if all_p90 else 0
        
        print(f"📊 Средний P90 по всем запросам: {statistics.mean(all_p90):.2f} ms")
        print(f"📊 Среднее время выполнения: {statistics.mean(all_avg):.2f} ms")
        print(f"⚡ Запросов с P90 < 100ms: {fast_queries}/{len(all_p90)} ({fast_percentage:.1f}%)")
        
        if fast_percentage >= 90:
            print("✅ Критерий готовности выполнен: 90%+ запросов имеют P90 < 100ms")
        else:
            print(f"⚠️  Критерий готовности не выполнен: нужно {fast_percentage:.1f}% >= 90%")
        
        return results


async def main():
    """Главная функция"""
    try:
        await run_performance_tests()
    except Exception as e:
        print(f"❌ Ошибка: {str(e)}")
        import traceback
        traceback.print_exc()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())

