from helpdesk.domain.chunk import Chunk
from helpdesk.retrieval.hybrid import fuse


def make_chunk(name: str) -> Chunk:
    return Chunk(
        chunk_id=name, parent_id=name, source="article", title=name, text=name
    )


def test_a_chunk_found_by_both_searches_wins():
    a, b, c = make_chunk("a"), make_chunk("b"), make_chunk("c")
    keyword = [(9.0, a), (8.0, b)]
    semantic = [(0.7, c), (0.6, b)]

    assert fuse([keyword, semantic])[0][1].chunk_id == "b"