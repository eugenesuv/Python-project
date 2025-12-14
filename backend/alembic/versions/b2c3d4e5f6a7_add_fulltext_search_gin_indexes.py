"""Add fulltext search GIN indexes

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2025-01-21 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = 'b2c3d4e5f6a7'
down_revision = 'a1b2c3d4e5f6'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Создаем GIN индексы для полнотекстового поиска на русском языке
    # Используем функциональные индексы на tsvector для name и description
    
    # GIN индекс для полнотекстового поиска по названию (name)
    # Используем 'russian' конфигурацию для поддержки русского языка
    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_places_name_tsvector_gin 
        ON places USING GIN (to_tsvector('russian', COALESCE(name, '')))
    """)
    
    # GIN индекс для полнотекстового поиска по описанию (description)
    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_places_description_tsvector_gin 
        ON places USING GIN (to_tsvector('russian', COALESCE(description, '')))
    """)
    
    # Комбинированный GIN индекс для поиска по name и description одновременно
    # Это ускорит запросы, которые ищут в обоих полях
    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_places_name_description_tsvector_gin 
        ON places USING GIN (
            to_tsvector('russian', COALESCE(name, '') || ' ' || COALESCE(description, ''))
        )
    """)


def downgrade() -> None:
    # Удаляем индексы в обратном порядке
    op.execute('DROP INDEX IF EXISTS ix_places_name_description_tsvector_gin')
    op.execute('DROP INDEX IF EXISTS ix_places_description_tsvector_gin')
    op.execute('DROP INDEX IF EXISTS ix_places_name_tsvector_gin')




