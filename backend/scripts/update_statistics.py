"""
Обновление статистики таблиц для оптимизатора PostgreSQL
"""
import asyncio
import sys
import os
from pathlib import Path

# Добавляем путь к корню проекта
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from sqlalchemy.ext.asyncio import create_async_engine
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


async def update_statistics():
    """Обновить статистику таблиц"""
    async with engine.begin() as conn:
        print("Обновление статистики таблиц...")
        await conn.execute(text("ANALYZE places;"))
        await conn.execute(text("ANALYZE reviews;"))
        print("✅ Статистика обновлена")


async def main():
    """Главная функция"""
    try:
        await update_statistics()
    except Exception as e:
        print(f"❌ Ошибка: {str(e)}")
        import traceback
        traceback.print_exc()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())




