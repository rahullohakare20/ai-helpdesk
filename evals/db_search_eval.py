"""Meaning search against hybrid search, both inside the database."""

import csv

from fastembed import TextEmbedding

from helpdesk.adapters.db import connect
from helpdesk.retrieval.hybrid import HybridSearch
from helpdesk.retrieval.semantic import MODEL_NAME
from helpdesk.retrieval.text_search import TextSearch
from helpdesk.retrieval.vector_db import VectorSearch


def main() -> None:
    with open("evals/datasets/retrieval.csv", encoding="utf-8-sig") as file:
        rows = list(csv.DictReader(file))

    with connect() as conn:
        meaning = VectorSearch(conn, TextEmbedding(MODEL_NAME), "article")
        words = TextSearch(conn, "article")
        methods = {
            "keyword": words,
            "meaning": meaning,
            "hybrid": HybridSearch(words, meaning),
        }
        print(f"{'method':10} {'hit@1':>6} {'hit@3':>6}")
        for name, search in methods.items():
            found = []
            for row in rows:
                hits = search.search(row["question"], top_k=10)
                ids = list(dict.fromkeys(chunk.parent_id for _, chunk in hits))
                found.append((row["article_id"], ids))
            at = [sum(a in ids[:n] for a, ids in found) / len(rows) for n in (1, 3)]
            print(f"{name:10} {at[0]:6.0%} {at[1]:6.0%}")


if __name__ == "__main__":
    main()
