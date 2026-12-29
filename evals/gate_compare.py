"""Which score best separates questions we can answer from ones we cannot?"""

import csv

from evidence_report import NOT_IN_OUR_ARTICLES
from fastembed import TextEmbedding
from fastembed.rerank.cross_encoder import TextCrossEncoder

from helpdesk.adapters.db import connect
from helpdesk.retrieval.semantic import MODEL_NAME
from helpdesk.retrieval.vector_db import VectorSearch

RERANKERS = [
    "Xenova/ms-marco-MiniLM-L-6-v2",
    "jinaai/jina-reranker-v1-turbo-en",
]


def best_mark(good: list[float], bad: list[float]) -> tuple[float, int, int]:
    """Pass mark that gets the most questions on the correct side."""

    def correct(mark: float) -> int:
        return sum(s >= mark for s in good) + sum(s < mark for s in bad)

    mark = max(sorted(good + bad), key=correct)
    return mark, sum(s >= mark for s in good), sum(s < mark for s in bad)


def report(name: str, good: list, bad: list) -> None:
    right = sum(article == row["article_id"] for _, article, row in good)
    mark, kept, refused = best_mark([score for score, _, _ in good], bad)
    print(
        f"{name:34} right article {right}/{len(good)} | mark {mark:6.2f}: "
        f"answers {kept}/{len(good)}, refuses {refused}/{len(bad)}"
    )


def main() -> None:
    with open("evals/datasets/retrieval.csv", encoding="utf-8-sig") as file:
        rows = list(csv.DictReader(file))

    with connect() as conn:
        search = VectorSearch(conn, TextEmbedding(MODEL_NAME), "article")

        def by_similarity(question):
            score, chunk = search.search(question, top_k=1)[0]
            return score, chunk.parent_id

        methods = {"similarity (no reranker)": by_similarity}
        for model in RERANKERS:
            reranker = TextCrossEncoder(model)

            def by_reranker(question, reranker=reranker):
                chunks = [c for _, c in search.search(question, top_k=10)]
                scores = reranker.rerank(question, [c.text for c in chunks])
                score, best = max(zip(scores, chunks), key=lambda pair: pair[0])
                return score, best.parent_id

            methods[model] = by_reranker

        for name, score_of in methods.items():
            good = [(*score_of(row["question"]), row) for row in rows]
            bad = [score_of(question)[0] for question in NOT_IN_OUR_ARTICLES]
            report(name, good, bad)


if __name__ == "__main__":
    main()
