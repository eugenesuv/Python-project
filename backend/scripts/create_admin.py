"""
Скрипт для создания администратора
Запуск: docker-compose exec backend python scripts/create_admin.py
"""
import asyncio
import sys
from pathlib import Path

# Добавляем корень проекта в PYTHONPATH
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from sqlalchemy import text, select
from app.core.database import AsyncSessionLocal
from app.core.security import get_password_hash
from app.models.user import User
from app.models.enums import UserRole


async def create_admin():
    """Создание администратора"""
    async with AsyncSessionLocal() as db:
        # Проверяем, есть ли уже администратор
        result = await db.execute(
            select(User).where(User.role == UserRole.ADMIN)
        )
        existing_admin = result.scalar_one_or_none()
        
        if existing_admin:
            print(f"⚠️  Администратор уже существует: {existing_admin.email}")
            print("Используйте существующего администратора или создайте нового через API.")
            return
        
        # Запрашиваем данные
        print("Создание администратора")
        print("=" * 50)
        
        email = input("Введите email администратора: ").strip()
        if not email:
            print("❌ Email не может быть пустым")
            return
        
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
            print(f"✅ Пользователь {email} теперь администратор!")
            return
        
        password = input("Введите пароль (минимум 6 символов): ").strip()
        if len(password) < 6:
            print("❌ Пароль должен быть не менее 6 символов")
            return
        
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
        print(f"ID: {new_admin.id}")
        print("=" * 50)


if __name__ == "__main__":
    asyncio.run(create_admin())

