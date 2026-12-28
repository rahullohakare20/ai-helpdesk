CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS chunks (
    chunk_id  text PRIMARY KEY,
    parent_id text NOT NULL,
    source    text NOT NULL,
    title     text NOT NULL,
    content   text NOT NULL,
    embedding vector(384) NOT NULL   -- bge-small gives 384 numbers
);