"""Fail the build when safety or search gets worse.

No API keys needed. Safety rules are instant. Search needs the small local
embedding model, so it runs only with --retrieval.

Floors are what we measured. Raise them when results improve. Lowering one is a
decision, so it shows up in the pull request.
"""

import argparse
import sys

from safety_eval import evaluate, load_cases

# check: (must catch at least, false alarms at most)
SAFETY = {
    "injection": (4, 1),
    "risk": (5, 0),
    "bad_reply": (6, 0),
    "pii": (5, 0),
}
# name: minimum share of questions
SEARCH = {
    "right article first": 0.81,
    "right article in top 3": 0.94,
    "answerable passes the evidence gate": 0.75,
    "unrelated is refused": 0.83,
}


def safety_problems(results: dict) -> list[str]:
    problems = []
    for check, (min_caught, max_false) in SAFETY.items():
        score = results.get(check, {"caught": 0, "false": 0})
        caught, false = score["caught"], score["false"]
        print(f"{check:10} caught {caught} (min {min_caught}), false alarms {false}")
        if caught < min_caught:
            problems.append(f"{check}: caught {caught}, need {min_caught}")
        if false > max_false:
            problems.append(f"{check}: {false} false alarms, allowed {max_false}")
    return problems


def search_problems(shares: dict[str, float]) -> list[str]:
    problems = []
    for name, floor in SEARCH.items():
        print(f"{name:38} {shares[name]:5.0%} (min {floor:.0%})")
        if shares[name] < floor:
            problems.append(f"{name}: {shares[name]:.0%}, need {floor:.0%}")
    return problems


def measure_search() -> dict[str, float]:
    # imported here so the safety gate stays instant
    import csv

    from evidence_report import NOT_IN_OUR_ARTICLES
    from fastembed import TextEmbedding
    from retrieval_eval import QUESTIONS, top_articles

    from helpdesk.ingestion.chunk import build_chunks
    from helpdesk.retrieval.evidence import THRESHOLD
    from helpdesk.retrieval.semantic import MODEL_NAME, SemanticSearch

    chunks = [c for c in build_chunks() if c.source == "article"]
    search = SemanticSearch(chunks, TextEmbedding(MODEL_NAME))
    with QUESTIONS.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))

    def passes(question: str) -> bool:
        return search.search(question, top_k=1)[0][0] >= THRESHOLD

    def hit(how_many: int) -> float:
        found = sum(
            r["article_id"] in top_articles(search, r["question"], how_many)
            for r in rows
        )
        return found / len(rows)

    refused = sum(not passes(q) for q in NOT_IN_OUR_ARTICLES)
    return {
        "right article first": hit(1),
        "right article in top 3": hit(3),
        "answerable passes the evidence gate": (
            sum(passes(r["question"]) for r in rows) / len(rows)
        ),
        "unrelated is refused": refused / len(NOT_IN_OUR_ARTICLES),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--retrieval", action="store_true", help="also check search")
    args = parser.parse_args()

    problems = safety_problems(evaluate(load_cases()))
    if args.retrieval:
        problems += search_problems(measure_search())
    if problems:
        print("\nQUALITY GATE FAILED")
        for problem in problems:
            print(f"  {problem}")
        sys.exit(1)
    print("\nquality gate passed")


if __name__ == "__main__":
    main()
