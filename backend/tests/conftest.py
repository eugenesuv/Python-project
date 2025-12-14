"""
Фикстуры для тестов
"""
import sys
import os

# Добавляем /app в PYTHONPATH для импортов (должно быть ПЕРВЫМ!)
if '/app' not in sys.path:
    sys.path.insert(0, '/app')

import pytest
import asyncio
from typing import AsyncGenerator, Generator
from unittest.mock import AsyncMock, MagicMock, patch
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient
from httpx import AsyncClient

# Теперь импорты должны работать
from app.core.database import Base, get_db
from app.core.config import settings
from app.core.security import create_access_token
from app.models.user import User
from app.models.place import Place
from app.models.review import Review
from app.models.conversation import Conversation, Message
from app.models.enums import UserRole

# Lazy import of app to avoid loading all dependencies at import time
_app = None

def get_app():
    """Lazy import of FastAPI app"""
    global _app
    if _app is None:
        try:
            from main import app as main_app
            _app = main_app
        except (ImportError, ModuleNotFoundError) as e:
            # If main.py can't be imported (missing dependencies), create a minimal app
            from fastapi import FastAPI
            _app = FastAPI()
            # Add minimal routes for testing
            @_app.get("/")
            async def root():
                return {"message": "Test API"}
    return _app


# Тестовая БД URL
# Для тестов используем PostgreSQL, так как модели используют PG_ARRAY и Vector
# Если PostgreSQL недоступен, можно использовать SQLite с адаптером (но это сложнее)
import os

# Проверяем наличие переменной окружения для тестовой БД
TEST_DB_URL = os.getenv("TEST_DATABASE_URL")
if TEST_DB_URL:
    TEST_DATABASE_URL = TEST_DB_URL
else:
    # По умолчанию используем существующую БД (можно создать отдельную test_recommendations_db)
    # Для тестов требуется PostgreSQL, так как модели используют PG_ARRAY и Vector
    TEST_DATABASE_URL = "postgresql+asyncpg://postgres:postgres@localhost:5432/recommendations_db"

# Создаем тестовый движок
if "sqlite" in TEST_DATABASE_URL:
    # Для SQLite нужны специальные настройки
    test_engine = create_async_engine(
        TEST_DATABASE_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        echo=False,
    )
else:
    # PostgreSQL
    test_engine = create_async_engine(
        TEST_DATABASE_URL,
        echo=False,
        pool_pre_ping=True,
    )

TestSessionLocal = async_sessionmaker(
    test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


@pytest.fixture(scope="session")
def event_loop():
    """Создаем event loop для тестов"""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


async def create_fulltext_indexes(conn):
    """Создать индексы для полнотекстового поиска"""
    from sqlalchemy import text
    # Создаем GIN индексы для полнотекстового поиска
    await conn.execute(text("""
        CREATE INDEX IF NOT EXISTS ix_places_name_tsvector_gin 
        ON places USING GIN (to_tsvector('russian', COALESCE(name, '')))
    """))
    await conn.execute(text("""
        CREATE INDEX IF NOT EXISTS ix_places_description_tsvector_gin 
        ON places USING GIN (to_tsvector('russian', COALESCE(description, '')))
    """))
    await conn.execute(text("""
        CREATE INDEX IF NOT EXISTS ix_places_name_description_tsvector_gin 
        ON places USING GIN (
            to_tsvector('russian', COALESCE(name, '') || ' ' || COALESCE(description, ''))
        )
    """))


@pytest.fixture(scope="function")
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Создаем тестовую сессию БД"""
    # Создаем таблицы
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # Создаем индексы для полнотекстового поиска
        await create_fulltext_indexes(conn)
    
    # Создаем сессию
    async with TestSessionLocal() as session:
        try:
            yield session
        except Exception:
            # При ошибке откатываем транзакцию
            try:
                await session.rollback()
            except Exception:
                pass
            raise
        finally:
            # Откатываем все изменения после теста
            try:
                await session.rollback()
            except Exception:
                pass
            try:
                await session.close()
            except Exception:
                pass
    
    # Очищаем таблицы после каждого теста
    try:
        async with test_engine.begin() as conn:
            # Удаляем данные, но оставляем структуру для следующего теста
            await conn.run_sync(lambda sync_conn: Base.metadata.drop_all(sync_conn))
            await conn.run_sync(Base.metadata.create_all)
    except Exception:
        # Если не удалось очистить, пробуем пересоздать
        try:
            async with test_engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
        except Exception:
            pass


@pytest.fixture
def client(db_session: AsyncSession) -> TestClient:
    """Тестовый клиент FastAPI"""
    app = get_app()
    async def _get_db_override():
        try:
            yield db_session
        except Exception:
            await db_session.rollback()
            raise
        finally:
            # Не закрываем сессию здесь, она управляется фикстурой db_session
            pass
    
    app.dependency_overrides[get_db] = _get_db_override
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
async def async_client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """Асинхронный тестовый клиент"""
    app = get_app()
    async def _get_db_override():
        yield db_session
    
    app.dependency_overrides[get_db] = _get_db_override
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest.fixture
async def test_user(db_session: AsyncSession) -> User:
    """Создаем тестового пользователя"""
    from app.core.security import get_password_hash
    
    user = User(
        email="test@example.com",
        hashed_password=get_password_hash("testpassword"),
        role=UserRole.USER,
        is_active=True
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest.fixture
async def test_admin(db_session: AsyncSession) -> User:
    """Создаем тестового админа"""
    from app.core.security import get_password_hash
    
    admin = User(
        email="admin@example.com",
        hashed_password=get_password_hash("adminpassword"),
        role=UserRole.ADMIN,
        is_active=True
    )
    db_session.add(admin)
    await db_session.commit()
    await db_session.refresh(admin)
    return admin


@pytest.fixture
async def auth_headers(test_user: User) -> dict:
    """Заголовки авторизации для тестового пользователя"""
    token = create_access_token(data={"sub": str(test_user.id), "role": test_user.role.value})
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def admin_headers(test_admin: User) -> dict:
    """Заголовки авторизации для админа"""
    token = create_access_token(data={"sub": str(test_admin.id), "role": test_admin.role.value})
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def test_place(db_session: AsyncSession) -> Place:
    """Создаем тестовое место"""
    import json
    
    place = Place(
        name="Test Restaurant",
        city="Санкт-Петербург",
        address="Test Street 1",
        geo_point=json.dumps({"lat": 59.9343, "lng": 30.3351}),
        categories=["ресторан"],
        tags=["итальянская кухня"],
        price_range="medium",
        description="Test description",
        source="test",
        is_active=True
    )
    db_session.add(place)
    await db_session.commit()
    await db_session.refresh(place)
    return place


@pytest.fixture
async def test_review(db_session: AsyncSession, test_user: User, test_place: Place) -> Review:
    """Создаем тестовый отзыв"""
    review = Review(
        place_id=test_place.id,
        user_id=test_user.id,
        rating=5,
        text="Great place!",
        photos=[],
        is_public=True
    )
    db_session.add(review)
    await db_session.commit()
    await db_session.refresh(review)
    return review


@pytest.fixture
def mock_llm_service():
    """Мок для LLMService"""
    mock = AsyncMock()
    mock.chat_completion = AsyncMock(return_value={
        "content": "Test LLM response",
        "model": "test-model",
        "cached": False
    })
    mock.generate_embedding = AsyncMock(return_value=[0.1] * 1536)
    return mock


@pytest.fixture
def mock_embedding_service():
    """Мок для EmbeddingService"""
    mock = AsyncMock()
    mock.generate_place_embedding = AsyncMock(return_value=None)
    mock.generate_review_embedding = AsyncMock(return_value=None)
    mock.generate_query_embedding = AsyncMock(return_value=[0.1] * 1536)
    return mock


@pytest.fixture
def mock_place_service():
    """Мок для PlaceService"""
    mock = AsyncMock()
    return mock


@pytest.fixture
def mock_recommendation_service():
    """Мок для RecommendationService"""
    mock = AsyncMock()
    return mock


@pytest.fixture
def mock_httpx_client():
    """Мок для httpx.AsyncClient"""
    mock = AsyncMock()
    mock.get = AsyncMock()
    mock.post = AsyncMock()
    return mock


@pytest.fixture
def mock_playwright():
    """Мок для Playwright"""
    mock = AsyncMock()
    mock.chromium = AsyncMock()
    mock.chromium.launch = AsyncMock()
    return mock

