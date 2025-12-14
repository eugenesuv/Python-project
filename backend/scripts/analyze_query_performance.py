"""
Скрипт для анализа производительности запросов с помощью EXPLAIN ANALYZE
"""
import asyncio
import json
import sys
import os
from pathlib import Path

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


async def explain_analyze_query(session: AsyncSession, query: str, params: dict = None) -> dict:
    """Выполнить EXPLAIN ANALYZE для запроса"""
    explain_query = f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {query}"
    
    result = await session.execute(text(explain_query), params or {})
    rows = result.fetchall()
    
    if rows:
        explain_data = rows[0][0]
        
        # asyncpg может вернуть уже распарсенный JSON или строку
        if isinstance(explain_data, str):
            explain_data = json.loads(explain_data)
        elif isinstance(explain_data, (list, dict)):
            # Уже распарсено
            pass
        else:
            # Попробуем преобразовать в строку и распарсить
            explain_data = json.loads(str(explain_data))
        
        # Если это список, берем первый элемент
        if isinstance(explain_data, list) and len(explain_data) > 0:
            return explain_data[0]
        elif isinstance(explain_data, dict):
            return explain_data
        
    return {}


async def analyze_common_queries():
    """Анализ часто используемых запросов"""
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
            },
            {
                "name": "Текстовый поиск по названию",
                "query": """
                    SELECT p.*, COALESCE(AVG(r.rating), 0) as avg_rating, COUNT(r.id) as review_count
                    FROM places p
                    LEFT JOIN reviews r ON p.id = r.place_id AND r.is_public = true
                    WHERE p.is_active = true AND (p.name ILIKE :query OR p.description ILIKE :query)
                    GROUP BY p.id
                    ORDER BY avg_rating DESC
                    LIMIT 100
                """,
                "params": {"query": "%джаз%"}
            }
        ]
        
        print("=" * 80)
        print("АНАЛИЗ ПРОИЗВОДИТЕЛЬНОСТИ ЗАПРОСОВ (EXPLAIN ANALYZE)")
        print("=" * 80)
        print()
        
        results = []
        
        for query_info in queries:
            print(f"📊 Запрос: {query_info['name']}")
            print("-" * 80)
            
            try:
                explain_result = await explain_analyze_query(
                    session, 
                    query_info['query'], 
                    query_info['params']
                )
                
                if explain_result:
                    plan = explain_result.get('Plan', {})
                    execution_time = explain_result.get('Execution Time', 0)
                    planning_time = explain_result.get('Planning Time', 0)
                    total_time = execution_time + planning_time
                    
                    # Проверяем использование индексов
                    index_scan = check_index_usage(plan)
                    
                    print(f"⏱️  Время выполнения: {execution_time:.2f} ms")
                    print(f"📋 Время планирования: {planning_time:.2f} ms")
                    print(f"⏱️  Общее время: {total_time:.2f} ms")
                    print(f"📊 Использование индексов: {'✅ Да' if index_scan else '❌ Нет'}")
                    
                    if index_scan:
                        indexes_used = get_indexes_used(plan)
                        if indexes_used:
                            print(f"📑 Индексы: {', '.join(indexes_used)}")
                    
                    # Проверяем тип сканирования
                    node_type = plan.get('Node Type', 'Unknown')
                    print(f"🔍 Тип операции: {node_type}")
                    
                    results.append({
                        "name": query_info['name'],
                        "execution_time": execution_time,
                        "planning_time": planning_time,
                        "total_time": total_time,
                        "uses_index": index_scan,
                        "indexes": get_indexes_used(plan),
                        "node_type": node_type
                    })
                else:
                    print("❌ Не удалось получить план выполнения")
                    results.append({
                        "name": query_info['name'],
                        "error": "Не удалось получить план"
                    })
                    
            except Exception as e:
                print(f"❌ Ошибка: {str(e)}")
                results.append({
                    "name": query_info['name'],
                    "error": str(e)
                })
            
            print()
        
        # Итоговая статистика
        print("=" * 80)
        print("ИТОГОВАЯ СТАТИСТИКА")
        print("=" * 80)
        
        successful_results = [r for r in results if 'error' not in r]
        if successful_results:
            avg_time = sum(r['total_time'] for r in successful_results) / len(successful_results)
            max_time = max(r['total_time'] for r in successful_results)
            min_time = min(r['total_time'] for r in successful_results)
            uses_index_count = sum(1 for r in successful_results if r.get('uses_index', False))
            
            print(f"📊 Среднее время выполнения: {avg_time:.2f} ms")
            print(f"⏱️  Минимальное время: {min_time:.2f} ms")
            print(f"⏱️  Максимальное время: {max_time:.2f} ms")
            print(f"✅ Запросов с использованием индексов: {uses_index_count}/{len(successful_results)}")
            
            # Проверка критериев готовности
            fast_queries = sum(1 for r in successful_results if r['total_time'] < 100)
            fast_percentage = (fast_queries / len(successful_results)) * 100
            
            print(f"⚡ Запросов < 100ms: {fast_queries}/{len(successful_results)} ({fast_percentage:.1f}%)")
            
            if fast_percentage >= 90:
                print("✅ Критерий готовности выполнен: 90%+ запросов < 100ms")
            else:
                print(f"⚠️  Критерий готовности не выполнен: нужно {fast_percentage:.1f}% >= 90%")
        
        return results


def check_index_usage(plan: dict) -> bool:
    """Проверяет, используется ли индекс в плане выполнения"""
    node_type = plan.get('Node Type', '')
    
    # Типы узлов, которые используют индексы
    index_node_types = [
        'Index Scan',
        'Index Only Scan',
        'Bitmap Index Scan',
        'Bitmap Heap Scan'
    ]
    
    # Проверяем текущий узел
    if node_type in index_node_types:
        return True
    
    # Рекурсивно проверяем дочерние узлы (может быть список или один узел)
    plans = plan.get('Plans', [])
    if not isinstance(plans, list):
        plans = [plans] if plans else []
    
    for child in plans:
        if isinstance(child, dict) and check_index_usage(child):
            return True
    
    return False


def get_indexes_used(plan: dict, indexes: list = None) -> list:
    """Получает список использованных индексов"""
    if indexes is None:
        indexes = []
    
    node_type = plan.get('Node Type', '')
    
    if node_type in ['Index Scan', 'Index Only Scan', 'Bitmap Index Scan']:
        index_name = plan.get('Index Name')
        if index_name and index_name not in indexes:
            indexes.append(index_name)
    
    # Рекурсивно проверяем дочерние узлы
    for child in plan.get('Plans', []):
        get_indexes_used(child, indexes)
    
    return indexes


async def main():
    """Главная функция"""
    try:
        await analyze_common_queries()
    except Exception as e:
        print(f"❌ Ошибка: {str(e)}")
        import traceback
        traceback.print_exc()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())

