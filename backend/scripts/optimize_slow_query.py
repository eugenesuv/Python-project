"""
Анализ и оптимизация медленного запроса
"""
import asyncio
import sys
import os
import json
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


async def analyze_slow_query():
    """Анализ медленного запроса"""
    async with AsyncSessionLocal() as session:
        # Запрос, который показывает P90 = 150ms
        query = """
            SELECT p.*, COALESCE(AVG(r.rating), 0) as avg_rating, COUNT(r.id) as review_count
            FROM places p
            LEFT JOIN reviews r ON p.id = r.place_id AND r.is_public = true
            WHERE p.is_active = true AND p.city = :city
            GROUP BY p.id
            ORDER BY avg_rating DESC
            LIMIT 100
        """
        
        params = {"city": "Санкт-Петербург"}
        
        print("=" * 80)
        print("АНАЛИЗ МЕДЛЕННОГО ЗАПРОСА")
        print("=" * 80)
        print()
        print("Запрос:")
        print(query)
        print()
        
        # EXPLAIN ANALYZE
        explain_query = f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {query}"
        result = await session.execute(text(explain_query), params)
        rows = result.fetchall()
        
        if rows:
            explain_data = rows[0][0]
            if isinstance(explain_data, str):
                explain_data = json.loads(explain_data)
            elif isinstance(explain_data, list) and len(explain_data) > 0:
                explain_data = explain_data[0]
            
            plan = explain_data.get('Plan', {})
            execution_time = explain_data.get('Execution Time', 0)
            planning_time = explain_data.get('Planning Time', 0)
            
            print(f"⏱️  Время выполнения: {execution_time:.2f} ms")
            print(f"📋 Время планирования: {planning_time:.2f} ms")
            print()
            
            # Выводим план выполнения
            print("План выполнения:")
            print(json.dumps(plan, indent=2, ensure_ascii=False))
            print()
            
            # Проверяем использование индексов
            def find_index_scans(plan_node, depth=0):
                """Рекурсивно находим все Index Scan узлы"""
                index_scans = []
                node_type = plan_node.get('Node Type', '')
                
                if node_type in ['Index Scan', 'Index Only Scan', 'Bitmap Index Scan']:
                    index_scans.append({
                        'type': node_type,
                        'index': plan_node.get('Index Name', 'N/A'),
                        'relation': plan_node.get('Relation Name', 'N/A'),
                        'rows': plan_node.get('Actual Rows', 0),
                        'cost': plan_node.get('Total Cost', 0)
                    })
                
                # Рекурсивно проверяем дочерние узлы
                plans = plan_node.get('Plans', [])
                if not isinstance(plans, list):
                    plans = [plans] if plans else []
                
                for child in plans:
                    if isinstance(child, dict):
                        index_scans.extend(find_index_scans(child, depth + 1))
                
                return index_scans
            
            index_scans = find_index_scans(plan)
            
            if index_scans:
                print("✅ Используемые индексы:")
                for scan in index_scans:
                    print(f"   - {scan['type']} на {scan['index']} (таблица: {scan['relation']})")
                    print(f"     Строк: {scan['rows']}, Стоимость: {scan['cost']:.2f}")
            else:
                print("❌ Индексы не используются!")
                print()
                print("💡 Рекомендации:")
                print("   1. Проверьте, что составной индекс ix_places_is_active_city существует")
                print("   2. Убедитесь, что условия WHERE соответствуют порядку полей в индексе")
                print("   3. Возможно, нужно добавить индекс на (is_active, city, id) для GROUP BY")


async def main():
    """Главная функция"""
    try:
        await analyze_slow_query()
    except Exception as e:
        print(f"❌ Ошибка: {str(e)}")
        import traceback
        traceback.print_exc()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())




