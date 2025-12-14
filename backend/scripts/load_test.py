"""
Load-тест: проверка производительности под нагрузкой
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
    pool_size=20,  # Увеличиваем пул для load-теста
    max_overflow=40,
)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def execute_query_async(session: AsyncSession, query: str, params: dict = None) -> float:
    """Выполнить один запрос и вернуть время выполнения"""
    start_time = time.perf_counter()
    try:
        result = await session.execute(text(query), params or {})
        result.fetchall()  # Не async для asyncpg
        end_time = time.perf_counter()
        return (end_time - start_time) * 1000  # Конвертируем в миллисекунды
    except Exception as e:
        print(f"Ошибка при выполнении запроса: {str(e)}")
        return -1


async def run_concurrent_queries(query: str, params: dict, num_requests: int, concurrency: int) -> List[float]:
    """Запустить несколько запросов параллельно"""
    times = []
    semaphore = asyncio.Semaphore(concurrency)
    
    async def run_with_semaphore():
        async with semaphore:
            async with AsyncSessionLocal() as session:
                return await execute_query_async(session, query, params)
    
    tasks = [run_with_semaphore() for _ in range(num_requests)]
    times = await asyncio.gather(*tasks)
    
    return [t for t in times if t >= 0]  # Фильтруем ошибки


async def run_load_test():
    """Запуск load-теста"""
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
        }
    ]
    
    print("=" * 80)
    print("LOAD-ТЕСТ: ПРОВЕРКА ПРОИЗВОДИТЕЛЬНОСТИ ПОД НАГРУЗКОЙ")
    print("=" * 80)
    print()
    
    # Параметры нагрузки
    num_requests = 100  # Общее количество запросов
    concurrency_levels = [5, 10, 20]  # Разные уровни параллелизма
    
    all_results = []
    
    for query_info in queries:
        print(f"📊 Тестирование: {query_info['name']}")
        print("-" * 80)
        
        query_results = []
        
        for concurrency in concurrency_levels:
            print(f"🔄 Параллелизм: {concurrency}, Запросов: {num_requests}")
            
            start_time = time.perf_counter()
            times = await run_concurrent_queries(
                query_info['query'],
                query_info['params'],
                num_requests,
                concurrency
            )
            end_time = time.perf_counter()
            total_time = end_time - start_time
            
            if not times:
                print("❌ Все запросы завершились с ошибкой")
                continue
            
            times.sort()
            
            stats = {
                "concurrency": concurrency,
                "num_requests": len(times),
                "total_time": total_time,
                "requests_per_second": len(times) / total_time,
                "min": min(times),
                "max": max(times),
                "avg": statistics.mean(times),
                "median": statistics.median(times),
                "p90": times[int(len(times) * 0.9)] if len(times) > 0 else 0,
                "p95": times[int(len(times) * 0.95)] if len(times) > 0 else 0,
                "p99": times[int(len(times) * 0.99)] if len(times) > 0 else 0,
                "std": statistics.stdev(times) if len(times) > 1 else 0
            }
            
            query_results.append(stats)
            
            print(f"⏱️  Общее время: {total_time:.2f} s")
            print(f"📊 Запросов в секунду: {stats['requests_per_second']:.2f}")
            print(f"⏱️  Среднее время: {stats['avg']:.2f} ms")
            print(f"📊 Медиана: {stats['median']:.2f} ms")
            print(f"📊 P90: {stats['p90']:.2f} ms")
            print(f"📊 P95: {stats['p95']:.2f} ms")
            print(f"📊 P99: {stats['p99']:.2f} ms")
            
            if stats['p90'] < 100:
                print("✅ P90 < 100ms - критерий выполнен")
            else:
                print(f"⚠️  P90 >= 100ms - критерий не выполнен")
            
            print()
        
        all_results.append({
            "name": query_info['name'],
            "results": query_results
        })
    
    # Итоговая статистика
    print("=" * 80)
    print("ИТОГОВАЯ СТАТИСТИКА LOAD-ТЕСТА")
    print("=" * 80)
    
    for result in all_results:
        print(f"\n📊 {result['name']}:")
        for stats in result['results']:
            print(f"  Параллелизм {stats['concurrency']}: "
                  f"P90={stats['p90']:.2f}ms, "
                  f"RPS={stats['requests_per_second']:.2f}")
    
    # Проверка критериев
    all_p90 = []
    for result in all_results:
        for stats in result['results']:
            all_p90.append(stats['p90'])
    
    if all_p90:
        fast_queries = sum(1 for p90 in all_p90 if p90 < 100)
        fast_percentage = (fast_queries / len(all_p90)) * 100
        
        print(f"\n⚡ Запросов с P90 < 100ms: {fast_queries}/{len(all_p90)} ({fast_percentage:.1f}%)")
        
        if fast_percentage >= 90:
            print("✅ Критерий готовности выполнен: 90%+ запросов имеют P90 < 100ms под нагрузкой")
        else:
            print(f"⚠️  Критерий готовности не выполнен: нужно {fast_percentage:.1f}% >= 90%")
    
    return all_results


async def main():
    """Главная функция"""
    try:
        await run_load_test()
    except Exception as e:
        print(f"❌ Ошибка: {str(e)}")
        import traceback
        traceback.print_exc()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())

