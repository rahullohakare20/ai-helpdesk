import sys

import numpy as np
from fastembed import TextEmbedding

from helpdesk.domain.chunk import Chunk
from helpdesk.ingestion.chunk import build_chunks

MODEL_NAME = "BAAI/bge-small-en-v1.5"


def normalise(vectors: np.ndarray) -> np.ndarray:
    """Make every arrow length 1, so a dot product equals cosine similarity."""
    return vectors / np.linalg.norm(vectors, axis=-1, keepdims=True)


class SemanticSearch:
    def __init__(self, chunks: list[Chunk], model):
        self.chunks, self.model = chunks, model
        # embed every chunk once, in advance
        texts = [chunk.text for chunk in chunks]
        self.vectors = normalise(np.array(list(model.passage_embed(texts))))

    def search(self, query: str, top_k: int = 3) -> list[tuple[float, Chunk]]:
        question = normalise(next(iter(self.model.query_embed(query))))
        scores = self.vectors @ question  # one similarity score per chunk
        best = np.argsort(-scores)[:top_k]
        return [(float(scores[i]), self.chunks[i]) for i in best]


def main() -> None:
    query = " ".join(sys.argv[1:]) or "money back"
    model = TextEmbedding(MODEL_NAME)
    chunks = build_chunks()
    for source in ("article", "ticket"):
        index = SemanticSearch([c for c in chunks if c.source == source], model)
        print(f"\n--- {source}s ---")
        for score, chunk in index.search(query):
            first_line = chunk.text.splitlines()[0]
            print(f"{score:5.2f}  {chunk.chunk_id:14} {first_line[:70]}")


if __name__ == "__main__":
    main()