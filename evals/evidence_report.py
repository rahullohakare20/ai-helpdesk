"""Compare scores for questions we can answer with questions we cannot."""

import csv

from fastembed import TextEmbedding

from helpdesk.adapters.db import connect
from helpdesk.retrieval.evidence import find_evidence
from helpdesk.retrieval.rerank import load_reranker
from helpdesk.retrieval.semantic import MODEL_NAME
from helpdesk.retrieval.vector_db import VectorSearch

NOT_IN_OUR_ARTICLES = [
    "What is the weather in Dubai today?",
    "Can I apply for a job at your company?",
    "How do I cook rice?",
    "Which phone should I buy?",
    "Please book a flight for me",
    "Who won the football match?",
]


def main() -> None:
    with open("evals/datasets/retrieval.csv", encoding="utf-8-sig") as file:
        answerable = list(csv.DictReader(file))

    reranker = load_reranker()
    with connect() as conn:
        search = VectorSearch(conn, TextEmbedding(MODEL_NAME), "article")

        print("answerable (similarity, right article first?)")
        for row in answerable:
            found = find_evidence(row["question"], search, reranker, float("-inf"))
            right = row["article_id"] in found.article_ids[:1]
            print(f"{found.best_score:7.2f}  {right!s:5}  {row['question'][:60]}")

        print("\nnot answerable")
        for question in NOT_IN_OUR_ARTICLES:
            found = find_evidence(question, search, reranker, float("-inf"))
            print(f"{found.best_score:7.2f}         {question}")


if __name__ == "__main__":
    main()
