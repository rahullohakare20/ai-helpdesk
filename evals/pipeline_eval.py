"""Run held-out tickets through the whole workflow and record what happened.

python evals/pipeline_eval.py --limit 20     run the tickets (uses model quota)
python evals/pipeline_eval.py --report       summarise, including your own marks
"""

import argparse
import csv
import random
import statistics
import time
from collections import Counter
from pathlib import Path

from helpdesk.adapters.db import connect
from helpdesk.adapters.llm import USAGE
from helpdesk.graph.build import build_graph, run_ticket
from helpdesk.graph.services import load_models, real_services
from helpdesk.ingestion.load import load_tickets
from helpdesk.ingestion.split import DATA, split_tickets

RESULTS = Path("evals/results/pipeline.csv")
FIELDS = [
    "ticket_id", "outcome", "reason", "priority", "seconds", "tokens_in",
    "tokens_out", "models", "subject", "body", "draft",
    "would_send", "note",  # you fill these two in
]  # fmt: skip


def run(limit: int, delay: float) -> None:
    if RESULTS.exists():
        raise SystemExit(f"{RESULTS} exists. Rename it first, to keep your marks.")
    tickets = load_tickets(DATA)
    split = split_tickets(tickets)
    held_out = [t for t in tickets if split[t.ticket_id] == "test"]
    sample = random.Random(7).sample(held_out, min(limit, len(held_out)))

    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    load_models()  # so loading time is not counted against the first ticket
    with connect() as conn, RESULTS.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, FIELDS)
        writer.writeheader()
        graph = build_graph(real_services(conn))
        for number, ticket in enumerate(sample, start=1):
            calls: list = []
            USAGE.set(calls)
            started = time.perf_counter()
            result = run_ticket(graph, ticket.subject, ticket.body)
            seconds = round(time.perf_counter() - started, 1)
            draft, triage = result.get("draft"), result.get("triage")
            writer.writerow(
                {
                    "ticket_id": ticket.ticket_id,
                    "outcome": result["outcome"],
                    "reason": result["reason"],
                    "priority": triage.priority if triage else "",
                    "seconds": seconds,
                    "tokens_in": sum(c.input_tokens for c in calls),
                    "tokens_out": sum(c.output_tokens for c in calls),
                    "models": " ".join(sorted({c.model for c in calls})),
                    "subject": result.get("subject", ""),
                    "body": result.get("body", ""),
                    "draft": draft.reply if draft else "",
                }
            )
            file.flush()  # keep what we have if the quota runs out
            print(f"{number}/{len(sample)} {result['outcome']:9} {seconds}s")
            time.sleep(delay)


def percentile(values: list[float], share: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, round(share * (len(ordered) - 1)))]


def report() -> None:
    with RESULTS.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))

    total = len(rows)
    print(f"held-out tickets: {total}\n")
    for outcome, count in Counter(r["outcome"] for r in rows).most_common():
        print(f"{outcome:10} {count:3}  {count / total:.0%}")
    print("\nwhy:")
    for reason, count in Counter(r["reason"] for r in rows).most_common():
        print(f"  {count:3}  {reason}")

    seconds = [float(r["seconds"]) for r in rows]
    tokens = [int(r["tokens_in"]) + int(r["tokens_out"]) for r in rows]
    print(f"\nseconds: median {statistics.median(seconds):.1f}, "
          f"95th percentile {percentile(seconds, 0.95):.1f}")  # fmt: skip
    print(f"tokens per ticket: average {statistics.mean(tokens):.0f}")

    marked = [r for r in rows if r["draft"] and r["would_send"].strip()]
    if marked:
        yes = sum(r["would_send"].strip().lower().startswith("y") for r in marked)
        print(f"drafts you would send unchanged: {yes}/{len(marked)}")
    else:
        print("fill in would_send (y/n) in the CSV to score the drafts")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--delay", type=float, default=10, help="seconds between")
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    if args.report:
        report()
    else:
        run(args.limit, args.delay)
        report()


if __name__ == "__main__":
    main()
