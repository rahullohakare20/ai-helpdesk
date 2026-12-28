from helpdesk.domain.chunk import Chunk

Results = list[tuple[float, Chunk]]


def fuse(result_lists: list[Results], top_k: int = 3, k: int = 60) -> Results:
    """Reciprocal Rank Fusion: use each chunk's position, not its raw score."""
    points: dict[str, float] = {}
    chunks: dict[str, Chunk] = {}
    for results in result_lists:
        for rank, (_, chunk) in enumerate(results, start=1):
            points[chunk.chunk_id] = points.get(chunk.chunk_id, 0.0) + 1 / (k + rank)
            chunks[chunk.chunk_id] = chunk
    best = sorted(points, key=lambda chunk_id: (-points[chunk_id], chunk_id))[:top_k]
    return [(points[chunk_id], chunks[chunk_id]) for chunk_id in best]


class HybridSearch:
    """Ask both searches, then merge their answers."""

    def __init__(self, keyword, semantic):
        self.keyword, self.semantic = keyword, semantic

    def search(self, query: str, top_k: int = 3) -> Results:
        depth = max(10, top_k)
        lists = [s.search(query, depth) for s in (self.keyword, self.semantic)]
        return fuse(lists, top_k)