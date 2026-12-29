from helpdesk.domain.chunk import Chunk
from helpdesk.retrieval.evidence import find_evidence


def chunk(article: str, text: str) -> Chunk:
    return Chunk(
        chunk_id=text, parent_id=article, source="article", title=text, text=text
    )


class FakeSearch:
    def __init__(self, *chunks):
        self.chunks = chunks

    def search(self, query, top_k):
        return [(0.5, item) for item in self.chunks]


class FakeReranker:
    def __init__(self, scores: dict[str, float]):
        self.scores = scores

    def rerank(self, query, documents):
        return [self.scores[text] for text in documents]


def test_reranker_order_wins_and_each_article_appears_once():
    search = FakeSearch(chunk("KB-1", "a"), chunk("KB-2", "b"), chunk("KB-2", "c"))
    reranker = FakeReranker({"a": 1.0, "b": 3.0, "c": 2.0})

    found = find_evidence("q", search, reranker, threshold=0)

    assert found.article_ids == ["KB-2", "KB-1"]
    assert found.enough


def test_weak_material_is_not_enough():
    search = FakeSearch(chunk("KB-1", "a"))

    found = find_evidence("q", search, FakeReranker({"a": -5.0}), threshold=0)

    assert not found.enough
    assert found.article_ids == []


def test_nothing_found_is_not_enough():
    assert not find_evidence("q", FakeSearch(), FakeReranker({})).enough
