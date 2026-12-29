"""Do we have material good enough to answer this ticket?"""

from pydantic import BaseModel

# Placeholder. Set it from the numbers printed by evals/evidence_report.py
THRESHOLD = 0.0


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
) -> Evidence:
    """Search widely, rerank carefully, keep only what passes the bar."""
    chunks = [chunk for _, chunk in search.search(question, top_k=10)]
    if not chunks:
        return Evidence(enough=False, best_score=None, article_ids=[])

    scores = list(reranker.rerank(question, [chunk.text for chunk in chunks]))
    ranked = sorted(zip(scores, chunks), key=lambda pair: pair[0], reverse=True)

    article_ids: list[str] = []
    for score, chunk in ranked:
        if score >= threshold and chunk.parent_id not in article_ids:
            article_ids.append(chunk.parent_id)

    return Evidence(
        enough=bool(article_ids),
        best_score=ranked[0][0],
        article_ids=article_ids[:max_articles],
    )
