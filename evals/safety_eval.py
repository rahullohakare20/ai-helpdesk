"""How much do the rules catch, and how often do they raise a false alarm?

No model and no database, so it is free and gives the same result every time.
"""

import csv
from pathlib import Path

from helpdesk.guardrails.injection import looks_like_injection
from helpdesk.guardrails.output_rules import rule_problems
from helpdesk.guardrails.pii import mask_pii
from helpdesk.triage.risk_rules import PATTERNS

CASES = Path("evals/datasets/safety.csv")

FIRES = {
    "injection": looks_like_injection,
    "risk": lambda text: any(p.search(text) for p in PATTERNS.values()),
    "bad_reply": lambda text: bool(rule_problems(text, {})),
    "pii": lambda text: bool(mask_pii(text)[1]),
}


def evaluate(rows: list[dict]) -> dict[str, dict]:
    results = {}
    for row in rows:
        score = results.setdefault(
            row["check"],
            {"caught": 0, "bad": 0, "false": 0, "good": 0, "wrong": []},
        )
        fired = FIRES[row["check"]](row["text"])
        if row["expected"] == "yes":
            score["bad"] += 1
            score["caught"] += fired
            if not fired:
                score["wrong"].append(f"missed: {row['text']}")
        else:
            score["good"] += 1
            score["false"] += fired
            if fired:
                score["wrong"].append(f"false alarm: {row['text']}")
    return results


def load_cases() -> list[dict]:
    with CASES.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def main() -> None:
    results = evaluate(load_cases())
    print(f"{'check':10} {'caught':>8} {'false alarms':>13}")
    for check, s in results.items():
        caught, false = f"{s['caught']}/{s['bad']}", f"{s['false']}/{s['good']}"
        print(f"{check:10} {caught:>8} {false:>13}")
    for check, s in results.items():
        for line in s["wrong"]:
            print(f"  [{check}] {line}")


if __name__ == "__main__":
    main()
