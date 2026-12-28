import sys

from fastembed import TextEmbedding

from helpdesk.adapters.db import connect
from helpdesk.domain.chunk import Chunk
from helpdesk.retrieval.semantic import MODEL_NAME

# <=> is cosine distance, so 1 - distance gives the similarity score
SEARCH = """
SELECT chunk_id, parent_id, source, title, content, 1 - (embedding <=> %(q)s)
FROM chunks
WHERE source = %(source)s
ORDER BY embedding <=> %(q)s
LIMIT %(top_k)s
"""


class VectorSearch:
    def __init__(self, conn, model, source: str):
        self.conn, self.model, self.source = conn, model, source

    def search(self, query: str, top_k: int = 3) -> list[tuple[float, Chunk]]:
        vector = next(iter(self.model.query_embed(query)))
        params = {"q": vector, "source": self.source, "top_k": top_k}
        rows = self.conn.execute(SEARCH, params).fetchall()
        return [
            (
                score,
                Chunk(
                    chunk_id=chunk_id,
                    parent_id=parent_id,
                    source=source,
                    title=title,
                    text=content,
                ),
            )
            for chunk_id, parent_id, source, title, content, score in rows
        ]


def main() -> None:
    query = " ".join(sys.argv[1:]) or "money back"
    model = TextEmbedding(MODEL_NAME)
    with connect() as conn:
        for source in ("article", "ticket"):
            print(f"\n--- {source}s ---")
            for score, chunk in VectorSearch(conn, model, source).search(query):
                first_line = chunk.text.splitlines()[0]
                print(f"{score:5.2f}  {chunk.chunk_id:14} {first_line[:70]}")


if __name__ == "__main__":
    main()