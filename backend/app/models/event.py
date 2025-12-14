from sqlalchemy import Column, Integer, DateTime, ForeignKey, Enum as SQLEnum, Index
from sqlalchemy.sql import func
from app.core.database import Base
from app.models.enums import EventType


class Event(Base):
    __tablename__ = "events"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    place_id = Column(Integer, ForeignKey("places.id"), nullable=False, index=True)
    type = Column(SQLEnum(EventType), nullable=False, index=True)
    ts = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)

    # Составной индекс для аналитики
    __table_args__ = (
        Index("idx_user_place_type", "user_id", "place_id", "type"),
        Index("idx_place_type_ts", "place_id", "type", "ts"),
    )

