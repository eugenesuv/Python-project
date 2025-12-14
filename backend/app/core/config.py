from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = "postgresql://postgres:postgres@localhost:5432/recommendations_db"
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    
    # Security
    SECRET_KEY: str = "your-secret-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # CORS
    CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:8000"]
    
    # LLM
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4-turbo-preview"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-1.5-flash"  # или "gemini-1.5-pro" для более качественных ответов (без префикса models/)
    LLM_PROVIDER: str = "gemini"  # "openai" or "gemini" - приоритет Gemini если ключ есть
    LLM_CACHE_TTL: int = 3600  # 1 hour
    
    # Telegram
    TELEGRAM_API_ID: str = ""
    TELEGRAM_API_HASH: str = ""
    TELEGRAM_CHANNELS: List[str] = []  # Список каналов для парсинга, например: ["@spb_places", "@restaurants_spb"]
    
    # Rate limiting
    RATE_LIMIT_PUBLIC_PER_MINUTE: int = 60  # Публичные эндпоинты
    RATE_LIMIT_AUTHENTICATED_PER_MINUTE: int = 120  # Аутентифицированные пользователи
    RATE_LIMIT_ADMIN_PER_MINUTE: int = 300  # Администраторы
    
    # Moderation
    MODERATION_ENABLED: bool = True
    
    # Fulltext search
    FULLTEXT_SEARCH_LANGUAGE: str = "russian"  # Язык для полнотекстового поиска PostgreSQL
    FULLTEXT_SEARCH_WEIGHT_NAME: float = 0.4  # Вес релевантности для name в ts_rank
    FULLTEXT_SEARCH_WEIGHT_DESCRIPTION: float = 0.1  # Вес релевантности для description в ts_rank
    
    # File upload
    UPLOAD_DIR: str = "uploads"  # Директория для загрузки файлов
    MAX_FILE_SIZE: int = 10 * 1024 * 1024  # 10 MB максимальный размер файла
    UPLOAD_URL_PREFIX: str = "/uploads"  # URL префикс для доступа к загруженным файлам
    
    class Config:
        env_file = ".env"
        case_sensitive = True
        extra = "ignore"  # Игнорировать дополнительные параметры из .env


settings = Settings()

