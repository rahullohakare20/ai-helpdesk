from helpdesk.domain.chunk import Chunk
from helpdesk.retrieval.evidence import find_evidence


def chunk(article: str, text: str) -> Chunk:
    return Chunk(
        chunk_id=text, parent_id=article, source="article", title=text, text=text
    )


class FakeSearch:
    """Returns the given chunks, all with the same similarity."""

    def __init__(self, *chunks, similarity: float = 0.8):
        self.chunks, self.similarity = chunks, similarity

    def search(self, query, top_k):
        return [(self.similarity, item) for item in self.chunks]


class FakeReranker:
    def __init__(self, scores: dict[str, float]):
        self.scores = scores

    def rerank(self, query, documents):
        return [self.scores[text] for text in documents]


def test_reranker_order_wins_and_each_article_appears_once():
    search = FakeSearch(chunk("KB-1", "a"), chunk("KB-2", "b"), chunk("KB-2", "c"))
    reranker = FakeReranker({"a": -11.0, "b": -9.0, "c": -10.0})

    found = find_evidence("q", search, reranker)

    assert found.article_ids == ["KB-2", "KB-1"]
    assert found.enough


def test_low_similarity_is_not_enough():
    search = FakeSearch(chunk("KB-1", "a"), similarity=0.4)

    found = find_evidence("q", search, FakeReranker({}))

    assert not found.enough
    assert found.article_ids == []


def test_nothing_found_is_not_enough():
    assert not find_evidence("q", FakeSearch(), FakeReranker({})).enough


def test_keyword_hits_join_the_candidates_but_do_not_open_the_gate():
    meaning = FakeSearch(chunk("KB-1", "a"))
    words = FakeSearch(chunk("KB-2", "b"))
    reranker = FakeReranker({"a": 1.0, "b": 2.0})

    found = find_evidence("q", meaning, reranker, keyword=words)
    weak = FakeSearch(chunk("KB-1", "a"), similarity=0.3)
    refused = find_evidence("q", weak, reranker, keyword=words)

    assert found.article_ids == ["KB-2", "KB-1"]
    assert not refused.enough
