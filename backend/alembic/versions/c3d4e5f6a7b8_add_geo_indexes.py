"""Add geo coordinates indexes

Revision ID: c3d4e5f6a7b8
Revises: b2c3d4e5f6a7
Create Date: 2025-01-22 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = 'c3d4e5f6a7b8'
down_revision = 'b2c3d4e5f6a7'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Частичный индекс для мест с координатами (ускоряет фильтрацию WHERE geo_point IS NOT NULL)
    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_places_geo_point_not_null 
        ON places (id) 
        WHERE geo_point IS NOT NULL
    """)
    
    # Функциональный индекс на извлеченные координаты для предварительной фильтрации
    # Это поможет ускорить поиск в радиусе, так как мы можем сначала отфильтровать по bounding box
    # Используем BTREE индекс для быстрого сравнения координат
    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_places_geo_lat_lng 
        ON places (
            CAST(geo_point::json->>'lat' AS NUMERIC),
            CAST(geo_point::json->>'lng' AS NUMERIC)
        )
        WHERE geo_point IS NOT NULL
    """)
    
    # Составной индекс для поиска активных мест с координатами
    # Часто используется: WHERE is_active = true AND geo_point IS NOT NULL
    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_places_is_active_geo 
        ON places (is_active, id)
        WHERE is_active = true AND geo_point IS NOT NULL
    """)


def downgrade() -> None:
    op.execute('DROP INDEX IF EXISTS ix_places_is_active_geo')
    op.execute('DROP INDEX IF EXISTS ix_places_geo_lat_lng')
    op.execute('DROP INDEX IF EXISTS ix_places_geo_point_not_null')




