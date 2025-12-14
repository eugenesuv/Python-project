from pydantic import BaseModel, field_validator, HttpUrl, Field
from typing import Optional, List
from datetime import datetime
import re


class ReviewCreate(BaseModel):
    place_id: int = Field(..., gt=0, description="ID места (должно быть положительным числом)")
    rating: int = Field(..., ge=1, le=5, description="Рейтинг от 1 до 5")
    text: Optional[str] = Field(None, max_length=5000, description="Текст отзыва (максимум 5000 символов)")
    photos: List[str] = Field(default_factory=list, max_length=10, description="Список URL фотографий (максимум 10)")

    @field_validator('text')
    @classmethod
    def validate_text(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        if len(v.strip()) < 3:
            raise ValueError('Текст отзыва должен содержать минимум 3 символа')
        if len(v) > 5000:
            raise ValueError('Текст отзыва не должен превышать 5000 символов')
        return v.strip()

    @field_validator('photos')
    @classmethod
    def validate_photos(cls, v: List[str]) -> List[str]:
        if len(v) > 10:
            raise ValueError('Максимум 10 фотографий на отзыв')
        
        # Валидация URL
        url_pattern = re.compile(
            r'^https?://'  # http:// or https://
            r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,6}\.?|'  # domain...
            r'localhost|'  # localhost...
            r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'  # ...or ip
            r'(?::\d+)?'  # optional port
            r'(?:/?|[/?]\S+)$', re.IGNORECASE)
        
        for photo_url in v:
            if not photo_url.strip():
                raise ValueError('URL фотографии не может быть пустым')
            if not url_pattern.match(photo_url):
                raise ValueError(f'Некорректный URL фотографии: {photo_url}')
        
        return v


class ReviewResponse(BaseModel):
    id: int
    place_id: int
    user_id: Optional[int]
    rating: int
    text: Optional[str]
    photos: List[str]
    is_public: bool
    created_at: datetime

    class Config:
        from_attributes = True


class ReviewSummary(BaseModel):
    """Схема для суммаризации отзывов"""
    summary: str
    pros: List[str]
    cons: List[str]
