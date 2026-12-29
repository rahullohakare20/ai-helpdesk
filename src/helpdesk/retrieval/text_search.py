from helpdesk.domain.chunk import Chunk

# any of the words may match (|), so a long ticket still finds something
SEARCH = """
WITH q AS (
    SELECT replace(plainto_tsquery('english', %(q)s)::text, '&', '|')::tsquery AS words
)
SELECT chunk_id, parent_id, source, title, content, ts_rank(search_text, q.words)
FROM chunks, q
WHERE source = %(source)s AND search_text @@ q.words
ORDER BY 6 DESC, chunk_id
LIMIT %(top_k)s
"""


class TextSearch:
    """Keyword search inside PostgreSQL."""

    def __init__(self, conn, source: str):
        self.conn, self.source = conn, source

    def search(self, query: str, top_k: int = 3) -> list[tuple[float, Chunk]]:
        params = {"q": query, "source": self.source, "top_k": top_k}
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
