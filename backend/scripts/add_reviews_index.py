"""
Добавление индекса на reviews для ускорения JOIN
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


async def add_index():
    """Добавить индекс на reviews"""
    async with engine.begin() as conn:
        print("Создание индекса на reviews (place_id, is_public)...")
        await conn.execute(text("""
            CREATE INDEX IF NOT EXISTS ix_reviews_place_id_is_public 
            ON reviews (place_id, is_public);
        """))
        print("✅ Индекс создан")


async def main():
    """Главная функция"""
    try:
        await add_index()
    except Exception as e:
        print(f"❌ Ошибка: {str(e)}")
        import traceback
        traceback.print_exc()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())




