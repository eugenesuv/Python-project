from pydantic import BaseModel, field_validator, HttpUrl, Field
from typing import Optional, List
from datetime import datetime
import re


class GeoPoint(BaseModel):
    """Модель для валидации географических координат"""
    lat: float = Field(..., ge=-90, le=90, description="Широта от -90 до 90")
    lng: float = Field(..., ge=-180, le=180, description="Долгота от -180 до 180")


class PlaceCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200, description="Название места")
    city: str = Field(..., min_length=1, max_length=100, description="Город")
    address: Optional[str] = Field(None, max_length=500, description="Адрес")
    geo_point: Optional[GeoPoint] = None
    categories: List[str] = Field(default_factory=list, max_length=20, description="Категории (максимум 20)")
    tags: List[str] = Field(default_factory=list, max_length=50, description="Теги (максимум 50)")
    price_range: Optional[str] = Field(None, description="Ценовой диапазон")
    hours_json: Optional[dict] = None
    description: Optional[str] = Field(None, max_length=5000, description="Описание места")
    source: Optional[str] = Field(None, max_length=100, description="Источник данных")

    @field_validator('name', 'city')
    @classmethod
    def validate_string_fields(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError('Поле не может быть пустым')
        if len(v.strip()) < 1:
            raise ValueError('Поле должно содержать минимум 1 символ')
        return v.strip()

    @field_validator('price_range')
    @classmethod
    def validate_price_range(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        allowed_values = ['budget', 'medium', 'expensive', 'luxury']
        if v.lower() not in allowed_values:
            raise ValueError(f'Ценовой диапазон должен быть одним из: {", ".join(allowed_values)}')
        return v.lower()

    @field_validator('categories')
    @classmethod
    def validate_categories(cls, v: List[str]) -> List[str]:
        if len(v) > 20:
            raise ValueError('Максимум 20 категорий')
        
        # Валидация каждого элемента
        for item in v:
            if not item or not item.strip():
                raise ValueError('Категория не может быть пустой')
            if len(item.strip()) > 100:
                raise ValueError('Категория не должна превышать 100 символов')
        
        return [item.strip() for item in v]

    @field_validator('tags')
    @classmethod
    def validate_tags(cls, v: List[str]) -> List[str]:
        if len(v) > 50:
            raise ValueError('Максимум 50 тегов')
        
        # Валидация каждого элемента
        for item in v:
            if not item or not item.strip():
                raise ValueError('Тег не может быть пустым')
            if len(item.strip()) > 100:
                raise ValueError('Тег не должен превышать 100 символов')
        
        return [item.strip() for item in v]

    @field_validator('description')
    @classmethod
    def validate_description(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        if len(v) > 5000:
            raise ValueError('Описание не должно превышать 5000 символов')
        return v.strip() if v.strip() else None

    @field_validator('geo_point', mode='before')
    @classmethod
    def validate_geo_point(cls, v):
        if v is None:
            return v
        if isinstance(v, dict):
            if 'lat' not in v or 'lng' not in v:
                raise ValueError('geo_point должен содержать lat и lng')
            try:
                lat = float(v['lat'])
                lng = float(v['lng'])
                if not (-90 <= lat <= 90):
                    raise ValueError('Широта должна быть от -90 до 90')
                if not (-180 <= lng <= 180):
                    raise ValueError('Долгота должна быть от -180 до 180')
                return GeoPoint(lat=lat, lng=lng)
            except (ValueError, TypeError):
                raise ValueError('Координаты должны быть числами')
        return v


class PlaceResponse(BaseModel):
    id: int
    name: str
    city: str
    address: Optional[str]
    geo_point: Optional[dict]
    categories: List[str]
    tags: List[str]
    price_range: Optional[str]
    hours_json: Optional[dict]
    description: Optional[str]
    source: Optional[str]
    is_active: bool
    created_at: datetime
    updated_at: datetime
    # Aggregated fields
    avg_rating: Optional[float] = None
    review_count: Optional[int] = None

    class Config:
        from_attributes = True


class PlaceSearch(BaseModel):
    query: Optional[str] = Field(None, max_length=200, description="Поисковый запрос")
    city: Optional[str] = Field(None, max_length=100, description="Город для фильтрации")
    categories: Optional[List[str]] = Field(None, max_length=20, description="Категории для фильтрации")
    price_range: Optional[str] = Field(None, description="Ценовой диапазон")
    min_rating: Optional[float] = Field(None, ge=0, le=5, description="Минимальный рейтинг (0-5)")
    limit: int = Field(1000, ge=1, le=10000, description="Лимит результатов (1-10000)")
    offset: int = Field(0, ge=0, description="Смещение для пагинации (>= 0)")

    @field_validator('query', 'city')
    @classmethod
    def validate_string_fields(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = v.strip()
        if len(v) == 0:
            return None
        return v

    @field_validator('categories')
    @classmethod
    def validate_categories(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        if v is None:
            return v
        if len(v) > 20:
            raise ValueError('Максимум 20 категорий')
        return [cat.strip() for cat in v if cat and cat.strip()]

    @field_validator('price_range')
    @classmethod
    def validate_price_range(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        allowed_values = ['budget', 'medium', 'expensive', 'luxury']
        if v.lower() not in allowed_values:
            raise ValueError(f'Ценовой диапазон должен быть одним из: {", ".join(allowed_values)}')
        return v.lower()


class PlaceNearbySearch(BaseModel):
    """Схема для поиска мест в радиусе от заданной точки"""
    lat: float = Field(..., ge=-90, le=90, description="Широта центра поиска (-90 до 90)")
    lng: float = Field(..., ge=-180, le=180, description="Долгота центра поиска (-180 до 180)")
    radius: float = Field(..., gt=0, le=10000, description="Радиус поиска в метрах (0-10000)")
    limit: int = Field(100, ge=1, le=1000, description="Лимит результатов (1-1000)")
    offset: int = Field(0, ge=0, description="Смещение для пагинации (>= 0)")
    
    @field_validator('radius')
    @classmethod
    def validate_radius(cls, v: float) -> float:
        if v <= 0:
            raise ValueError('Радиус должен быть больше 0')
        if v > 10000:
            raise ValueError('Радиус не должен превышать 10000 метров (10 км)')
        return v


class PlaceNearbyResponse(PlaceResponse):
    """Ответ с информацией о месте и расстоянием до него"""
    distance_meters: float = Field(..., description="Расстояние до места в метрах")

