"""
Автоматическое создание администратора с заданными данными
Запуск: docker-compose exec backend python scripts/create_admin_auto.py
Или с переменными окружения:
EMAIL=admin@example.com PASSWORD=admin123 docker-compose exec backend python scripts/create_admin_auto.py
"""
import asyncio
import os
import sys
from pathlib import Path

# Добавляем корень проекта в PYTHONPATH
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from sqlalchemy import select
from app.core.database import AsyncSessionLocal
from app.core.security import get_password_hash
from app.models.user import User
from app.models.enums import UserRole


async def create_admin_auto(email: str = None, password: str = None):
    """Автоматическое создание администратора"""
    async with AsyncSessionLocal() as db:
        # Получаем данные из переменных окружения или аргументов
        email = email or os.getenv("EMAIL", "admin@example.com")
        password = password or os.getenv("PASSWORD", "admin123")
        
        # Проверяем, есть ли уже администратор
        result = await db.execute(
            select(User).where(User.role == UserRole.ADMIN)
        )
        existing_admin = result.scalar_one_or_none()
        
        if existing_admin:
            print(f"⚠️  Администратор уже существует: {existing_admin.email}")
            return existing_admin
        
        # Проверяем, не существует ли пользователь с таким email
        result = await db.execute(
            select(User).where(User.email == email)
        )
        existing_user = result.scalar_one_or_none()
        
        if existing_user:
            # Обновляем роль существующего пользователя
            print(f"⚠️  Пользователь с email {email} уже существует. Обновляем роль на ADMIN...")
            existing_user.role = UserRole.ADMIN
            await db.commit()
            await db.refresh(existing_user)
            print(f"✅ Пользователь {email} теперь администратор!")
            return existing_user
        
        # Создаем администратора
        hashed_password = get_password_hash(password)
        new_admin = User(
            email=email,
            hashed_password=hashed_password,
            role=UserRole.ADMIN,
            is_active=True
        )
        db.add(new_admin)
        await db.commit()
        await db.refresh(new_admin)
        
        print("=" * 50)
        print(f"✅ Администратор успешно создан!")
        print(f"Email: {email}")
        print(f"Password: {password}")
        print(f"ID: {new_admin.id}")
        print("=" * 50)
        print("⚠️  ВАЖНО: Сохраните эти данные в безопасном месте!")
        print("=" * 50)
        
        return new_admin


if __name__ == "__main__":
    asyncio.run(create_admin_auto())

