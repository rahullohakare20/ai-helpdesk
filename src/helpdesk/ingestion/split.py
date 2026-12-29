import csv
import random
from collections import defaultdict
from pathlib import Path

from helpdesk.domain.ticket import Ticket
from helpdesk.ingestion.load import load_tickets

DATA = Path("data/ticket_data.csv")
MANIFEST = Path("data/split.csv")


def split_tickets(
    tickets: list[Ticket], test_share: float = 0.2, seed: int = 42
) -> dict[str, str]:
    """Map each ticket ID to 'knowledge' or 'test', keeping the mix of types."""
    ids_by_type: dict[str, set[str]] = defaultdict(set)
    for ticket in tickets:
        ids_by_type[ticket.type].add(ticket.ticket_id)

    rng = random.Random(seed)
    split: dict[str, str] = {}
    for ticket_type in sorted(ids_by_type):
        ids = sorted(ids_by_type[ticket_type])
        rng.shuffle(ids)
        test_count = round(len(ids) * test_share)
        for position, ticket_id in enumerate(ids):
            split[ticket_id] = "test" if position < test_count else "knowledge"
    return split


def main() -> None:
    split = split_tickets(load_tickets(DATA))
    with MANIFEST.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["ticket_id", "split"])
        writer.writerows(sorted(split.items()))

    test_count = sum(1 for name in split.values() if name == "test")
    print(f"knowledge={len(split) - test_count} test={test_count}")


if __name__ == "__main__":
    main()