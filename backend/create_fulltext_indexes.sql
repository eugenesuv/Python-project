-- Создание GIN индексов для полнотекстового поиска
-- GIN индекс для полнотекстового поиска по названию (name)
CREATE INDEX IF NOT EXISTS ix_places_name_tsvector_gin 
ON places USING GIN (to_tsvector('russian', COALESCE(name, '')));

-- GIN индекс для полнотекстового поиска по описанию (description)
CREATE INDEX IF NOT EXISTS ix_places_description_tsvector_gin 
ON places USING GIN (to_tsvector('russian', COALESCE(description, '')));

-- Комбинированный GIN индекс для поиска по name и description одновременно
CREATE INDEX IF NOT EXISTS ix_places_name_description_tsvector_gin 
ON places USING GIN (
    to_tsvector('russian', COALESCE(name, '') || ' ' || COALESCE(description, ''))
);




