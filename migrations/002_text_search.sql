-- keyword search: PostgreSQL keeps the list of words up to date by itself
ALTER TABLE chunks ADD COLUMN IF NOT EXISTS search_text tsvector
    GENERATED ALWAYS AS (to_tsvector('english', content)) STORED;

CREATE INDEX IF NOT EXISTS chunks_search_text ON chunks USING GIN (search_text);
