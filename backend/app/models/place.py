from sqlalchemy import Column, Integer, String, JSON, Boolean, DateTime, Float, Text, ARRAY
from sqlalchemy.dialects.postgresql import ARRAY as PG_ARRAY
from sqlalchemy.sql import func
from pgvector.sqlalchemy import Vector
from app.core.database import Base


class Place(Base):
    __tablename__ = "places"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False, index=True)
    city = Column(String, nullable=False, index=True)
    address = Column(String, nullable=True)
    geo_point = Column(String, nullable=True)  # JSON: {"lat": float, "lng": float}
    categories = Column(PG_ARRAY(String), nullable=False, default=[])
    tags = Column(PG_ARRAY(String), nullable=False, default=[])
    price_range = Column(String, nullable=True)  # "budget", "medium", "expensive", "luxury"
    hours_json = Column(JSON, nullable=True)  # {"monday": "10:00-22:00", ...}
    description = Column(Text, nullable=True)
    source = Column(String, nullable=True)  # "telegram", "web", "manual"
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class PlaceEmbedding(Base):
    __tablename__ = "place_embeddings"

    place_id = Column(Integer, primary_key=True, index=True)
    embedding = Column(Vector(1536), nullable=False)  # OpenAI embedding dimension
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

