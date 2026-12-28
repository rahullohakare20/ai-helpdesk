import csv
from pathlib import Path

from fastembed import TextEmbedding

from helpdesk.ingestion.chunk import build_chunks
from helpdesk.retrieval.hybrid import HybridSearch
from helpdesk.retrieval.keyword import KeywordSearch
from helpdesk.retrieval.semantic import MODEL_NAME, SemanticSearch

QUESTIONS = Path("evals/datasets/retrieval.csv")


def top_articles(search, question: str, how_many: int) -> list[str]:
    """Best distinct articles: several chunks can belong to the same one."""
    hits = search.search(question, top_k=40)
    return list(dict.fromkeys(chunk.parent_id for _, chunk in hits))[:how_many]


def main() -> None:
    chunks = [c for c in build_chunks() if c.source == "article"]
    keyword = KeywordSearch(chunks)
    semantic = SemanticSearch(chunks, TextEmbedding(MODEL_NAME))
    searches = {
        "keyword": keyword,
        "semantic": semantic,
        "hybrid": HybridSearch(keyword, semantic),
    }
    with QUESTIONS.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))

    print(f"{'method':10} {'hit@1':>6} {'hit@3':>6}")
    for name, search in searches.items():
        scores = []
        for how_many in (1, 3):
            found = sum(
                r["article_id"] in top_articles(search, r["question"], how_many)
                for r in rows
            )
            scores.append(found / len(rows))
        print(f"{name:10} {scores[0]:6.0%} {scores[1]:6.0%}")


if __name__ == "__main__":
    main()