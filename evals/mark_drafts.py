"""Show one draft at a time and record your answer. The text is never changed.

Usage: python evals/mark_drafts.py
"""

import csv
import textwrap
from pathlib import Path

RESULTS = Path("evals/results/pipeline.csv")


def wrapped(text: str) -> str:
    """Break long lines for the screen only. The file keeps the original."""
    return "\n".join(textwrap.fill(line, 80) for line in text.splitlines())


def save(rows: list[dict]) -> None:
    with RESULTS.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    with RESULTS.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))

    todo = [r for r in rows if r["draft"] and not r["would_send"].strip()]
    for number, row in enumerate(todo, start=1):
        print("\n" + "=" * 80)
        print(f"{number} of {len(todo)}   {row['outcome']}: {row['reason']}")
        print(f"\nSUBJECT: {row['subject']}\n\n{wrapped(row['body'])}")
        print(f"\n--- DRAFT REPLY ---\n{wrapped(row['draft'])}\n")

        answer = ""
        while answer not in ("y", "n", "q"):
            answer = input("Send it unchanged? y / n / q to stop: ").strip().lower()
        if answer == "q":
            break
        row["would_send"] = answer
        if answer == "n":
            row["note"] = input("Why not (a few words): ").strip()
        save(rows)  # after every answer, so nothing is lost

    print("\nSaved. Now run: python evals/pipeline_eval.py --report")


if __name__ == "__main__":
    main()
