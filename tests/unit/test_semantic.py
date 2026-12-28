import numpy as np

from helpdesk.domain.chunk import Chunk
from helpdesk.retrieval.semantic import SemanticSearch


class FakeModel:
    """Stands in for the real model: no download, same result every time."""

    def _vector(self, text: str) -> np.ndarray:
        money = any(word in text for word in ("money", "refund"))
        return np.array([1.0, 0.1]) if money else np.array([0.1, 1.0])

    def passage_embed(self, texts):
        return (self._vector(text) for text in texts)

    def query_embed(self, text):
        return iter([self._vector(text)])


def make_chunk(name: str, text: str) -> Chunk:
    return Chunk(
        chunk_id=name, parent_id=name, source="article", title=name, text=text
    )


def test_closest_meaning_comes_first():
    chunks = [make_chunk("outage", "site is down"), make_chunk("billing", "refund")]

    results = SemanticSearch(chunks, FakeModel()).search("money back")

    assert results[0][1].chunk_id == "billing"