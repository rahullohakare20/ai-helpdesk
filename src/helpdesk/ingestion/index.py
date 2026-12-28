from fastembed import TextEmbedding

from helpdesk.adapters.db import connect
from helpdesk.domain.chunk import Chunk
from helpdesk.ingestion.chunk import build_chunks
from helpdesk.retrieval.semantic import MODEL_NAME

UPSERT = """
INSERT INTO chunks (chunk_id, parent_id, source, title, content, embedding)
VALUES (%s, %s, %s, %s, %s, %s)
ON CONFLICT (chunk_id) DO UPDATE SET
    parent_id = EXCLUDED.parent_id,
    title = EXCLUDED.title,
    content = EXCLUDED.content,
    embedding = EXCLUDED.embedding
"""


def changed_chunks(chunks: list[Chunk], stored: dict[str, str]) -> list[Chunk]:
    """Only new or edited chunks need a new embedding."""
    return [c for c in chunks if stored.get(c.chunk_id) != c.text]


def index_chunks(conn, chunks: list[Chunk], model) -> tuple[int, int]:
    stored = dict(conn.execute("SELECT chunk_id, content FROM chunks").fetchall())
    todo = changed_chunks(chunks, stored)
    stale = list(set(stored) - {c.chunk_id for c in chunks})

    vectors = list(model.passage_embed([c.text for c in todo])) if todo else []
    with conn.transaction():  # all or nothing
        for c, vector in zip(todo, vectors, strict=True):
            row = (c.chunk_id, c.parent_id, c.source, c.title, c.text, vector)
            conn.execute(UPSERT, row)
        if stale:
            conn.execute("DELETE FROM chunks WHERE chunk_id = ANY(%s)", (stale,))
    return len(todo), len(stale)


def main() -> None:
    with connect() as conn:
        saved, removed = index_chunks(conn, build_chunks(), TextEmbedding(MODEL_NAME))
    print(f"saved={saved} removed={removed}")


if __name__ == "__main__":
    main()