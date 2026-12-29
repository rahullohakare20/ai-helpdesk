"""Do we have material good enough to answer this ticket?"""

from pydantic import BaseModel

from helpdesk.retrieval.hybrid import fuse

# Top similarity needed. Chosen with evals/gate_compare.py on 22 questions.
THRESHOLD = 0.62


class Evidence(BaseModel):
    enough: bool
    best_score: float | None
    article_ids: list[str]


def find_evidence(
    question: str,
    search,
    reranker,
    threshold: float = THRESHOLD,
    max_articles: int = 2,
    keyword=None,
) -> Evidence:
    """Similarity decides whether to answer. Keywords add candidates.
    The reranker decides the order.
    """
    results = search.search(question, top_k=10)
    best = max((score for score, _ in results), default=None)
    if best is None or best < threshold:
        return Evidence(enough=False, best_score=best, article_ids=[])

    if keyword:
        # the gate above stays on similarity: fused scores mean something else
        results = fuse([results, keyword.search(question, top_k=10)], top_k=10)
    chunks = [chunk for _, chunk in results]
    scores = list(reranker.rerank(question, [chunk.text for chunk in chunks]))
    ranked = sorted(zip(scores, chunks), key=lambda pair: pair[0], reverse=True)
    article_ids = list(dict.fromkeys(chunk.parent_id for _, chunk in ranked))

    return Evidence(
        enough=True, best_score=best, article_ids=article_ids[:max_articles]
    )
