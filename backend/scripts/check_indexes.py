"""
Проверка индексов в БД
"""
import asyncio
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


async def check_indexes():
    """Проверить индексы на таблице places"""
    async with AsyncSessionLocal() as session:
        # Получаем список всех индексов
        result = await session.execute(text("""
            SELECT 
                indexname, 
                indexdef 
            FROM pg_indexes 
            WHERE tablename = 'places'
            ORDER BY indexname;
        """))
        
        rows = result.fetchall()
        
        print("=" * 80)
        print("ИНДЕКСЫ НА ТАБЛИЦЕ places")
        print("=" * 80)
        print()
        
        for row in rows:
            print(f"📑 {row[0]}")
            print(f"   {row[1]}")
            print()
        
        # Проверяем статистику использования индексов
        result2 = await session.execute(text("""
            SELECT 
                indexrelname as indexname,
                idx_scan as index_scans,
                idx_tup_read as tuples_read,
                idx_tup_fetch as tuples_fetched
            FROM pg_stat_user_indexes
            WHERE tablename = 'places'
            ORDER BY idx_scan DESC;
        """))
        
        rows2 = result2.fetchall()
        
        print("=" * 80)
        print("СТАТИСТИКА ИСПОЛЬЗОВАНИЯ ИНДЕКСОВ")
        print("=" * 80)
        print()
        
        for row in rows2:
            print(f"📊 {row[0]}")
            print(f"   Сканирований: {row[1]}")
            print(f"   Прочитано кортежей: {row[2]}")
            print(f"   Получено кортежей: {row[3]}")
            print()


async def main():
    """Главная функция"""
    try:
        await check_indexes()
    except Exception as e:
        print(f"❌ Ошибка: {str(e)}")
        import traceback
        traceback.print_exc()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
