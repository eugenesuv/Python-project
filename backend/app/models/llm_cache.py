from sqlalchemy import Column, Integer, String, JSON, DateTime, Index
from sqlalchemy.sql import func
from app.core.database import Base


class LLMCache(Base):
    __tablename__ = "llm_cache"

    id = Column(Integer, primary_key=True, index=True)
    key = Column(String, unique=True, nullable=False, index=True)  # Хэш запроса
    answer_json = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    ttl_until = Column(DateTime(timezone=True), nullable=False, index=True)

    __table_args__ = (
        Index("idx_ttl_until", "ttl_until"),
    )

