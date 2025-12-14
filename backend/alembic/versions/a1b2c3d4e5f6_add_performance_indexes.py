"""Add performance indexes

Revision ID: a1b2c3d4e5f6
Revises: 26d1c32cf993
Create Date: 2025-01-20 12:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = 'a1b2c3d4e5f6'
down_revision = '26d1c32cf993'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # GIN индексы для массивов (categories, tags)
    # Используются для операторов && (пересечение массивов), @> (содержит), <@ (содержится в)
    op.execute('CREATE INDEX IF NOT EXISTS ix_places_categories_gin ON places USING GIN (categories)')
    op.execute('CREATE INDEX IF NOT EXISTS ix_places_tags_gin ON places USING GIN (tags)')
    
    # Индексы на часто используемые фильтры
    # Частичный индекс на price_range (только для NOT NULL значений)
    op.execute('CREATE INDEX IF NOT EXISTS ix_places_price_range ON places (price_range) WHERE price_range IS NOT NULL')
    op.create_index('ix_places_is_active', 'places', ['is_active'], unique=False)
    
    # Составные индексы для сложных запросов
    # Часто используется: WHERE is_active = true AND city = '...'
    op.create_index('ix_places_is_active_city', 'places', ['is_active', 'city'], unique=False)
    
    # Для фильтров: WHERE is_active = true AND city = '...' AND price_range = '...'
    op.create_index('ix_places_is_active_city_price', 'places', ['is_active', 'city', 'price_range'], unique=False)
    
    # Для фильтров с категориями: WHERE is_active = true AND city = '...' AND categories && ARRAY[...]
    # GIN индекс на categories уже покрывает это, но добавим составной для is_active + city
    # (GIN индекс будет использоваться для categories отдельно)
    
    # Дополнительный индекс для сортировки по created_at (может использоваться в запросах)
    op.create_index('ix_places_created_at', 'places', ['created_at'], unique=False)
    
    # Индекс на reviews для ускорения JOIN с фильтром is_public
    # Используется в запросах: WHERE place_id = ? AND is_public = true
    op.create_index('ix_reviews_place_id_is_public', 'reviews', ['place_id', 'is_public'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_reviews_place_id_is_public', table_name='reviews')
    op.drop_index('ix_places_created_at', table_name='places')
    op.drop_index('ix_places_is_active_city_price', table_name='places')
    op.drop_index('ix_places_is_active_city', table_name='places')
    op.drop_index('ix_places_is_active', table_name='places')
    op.drop_index('ix_places_price_range', table_name='places')
    op.execute('DROP INDEX IF EXISTS ix_places_tags_gin')
    op.execute('DROP INDEX IF EXISTS ix_places_categories_gin')

