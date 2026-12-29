from helpdesk.domain.chunk import Chunk
from helpdesk.ingestion.index import changed_chunks


def make_chunk(name: str, text: str) -> Chunk:
    return Chunk(
        chunk_id=name, parent_id=name, source="article", title=name, text=text
    )


def test_only_new_or_edited_chunks_are_embedded_again():
    stored = {"same": "a", "edited": "b"}
    chunks = [
        make_chunk("same", "a"),
        make_chunk("edited", "b2"),
        make_chunk("new", "c"),
    ]

    todo = changed_chunks(chunks, stored)

    assert [c.chunk_id for c in todo] == ["edited", "new"]