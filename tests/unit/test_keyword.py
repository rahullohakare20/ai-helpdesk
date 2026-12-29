from helpdesk.domain.chunk import Chunk
from helpdesk.retrieval.keyword import KeywordSearch


def make_chunk(name: str, text: str) -> Chunk:
    return Chunk(
        chunk_id=name, parent_id=name, source="article", title=name, text=text
    )


INDEX = KeywordSearch(
    [
        make_chunk("billing", "refund for a duplicate invoice charge"),
        make_chunk("outage", "the service is down and unreachable"),
    ]
)


def test_the_matching_chunk_comes_first():
    assert INDEX.search("please refund this charge")[0][1].chunk_id == "billing"


def test_no_shared_words_means_no_result():
    assert INDEX.search("money back") == []