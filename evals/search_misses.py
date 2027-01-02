"""Show the questions search gets wrong: python evals/search_misses.py"""

import csv

from evidence_report import NOT_IN_OUR_ARTICLES
from fastembed import TextEmbedding
from retrieval_eval import QUESTIONS

from helpdesk.ingestion.chunk import build_chunks
from helpdesk.retrieval.evidence import THRESHOLD
from helpdesk.retrieval.semantic import MODEL_NAME, SemanticSearch


def best(search, question: str) -> list[tuple[float, str]]:
    """The three closest different articles and their scores."""
    found: dict[str, tuple[float, str]] = {}
    for score, chunk in search.search(question, top_k=40):
        found.setdefault(chunk.parent_id, (score, chunk.chunk_id))
    return list(found.values())[:3]


def main() -> None:
    chunks = [c for c in build_chunks() if c.source == "article"]
    search = SemanticSearch(chunks, TextEmbedding(MODEL_NAME))
    with QUESTIONS.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    print("WRONG ARTICLE FIRST")
    for row in rows:
        hits = best(search, row["question"])
        if not hits[0][1].startswith(row["article_id"] + "#"):
            shown = ", ".join(f"{name} {score:.2f}" for score, name in hits)
            print(f"  want {row['article_id']}: {row['question']}\n      got {shown}")
    print(f"UNRELATED BUT LET THROUGH (score {THRESHOLD} or more)")
    for question in NOT_IN_OUR_ARTICLES:
        score, name = best(search, question)[0]
        if score >= THRESHOLD:
            print(f"  {question} -> {name} {score:.2f}")


if __name__ == "__main__":
    main()
