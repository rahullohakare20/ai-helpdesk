"""Which tickets does the AI answer by itself? Uses the real models.

Run after indexing: python evals/auto_eval.py
"""

import csv
import time
from pathlib import Path

from helpdesk.adapters.db import connect
from helpdesk.graph.build import build_graph, run_ticket
from helpdesk.graph.services import real_services

CASES = Path("evals/datasets/auto_answer.csv")


def main() -> None:
    with CASES.open(encoding="utf-8", newline="") as file:
        cases = list(csv.DictReader(file))
    sent = wrong_sends = 0
    with connect() as conn:
        graph = build_graph(real_services(conn))
        for case in cases:
            result = run_ticket(graph, "", case["question"])
            got = "ai" if result["outcome"] == "auto_sent" else "person"
            sent += got == "ai"
            wrong_sends += got == "ai" and case["expected"] == "person"
            mark = "ok  " if got == case["expected"] else "DIFF"
            print(f"{mark} {got:6} {case['question'][:55]:55} {result['reason']}")
            draft = result.get("draft")
            if got == "ai" and case["expected"] == "person" and draft:
                print(f"       {draft.kind} from {draft.article_ids}: {draft.reply}")
            time.sleep(20)  # stay inside the free per-minute limit
    wanted = sum(c["expected"] == "ai" for c in cases)
    print(f"\nsent by AI: {sent} (hoped for {wanted}), sent wrongly: {wrong_sends}")


if __name__ == "__main__":
    main()
