import csv
from pathlib import Path

from helpdesk.domain.ticket import Ticket


def load_tickets(path: Path) -> list[Ticket]:
    """Read the CSV and validate every row."""
    with path.open(encoding="utf-8-sig", newline="") as file:
        return [Ticket.model_validate(row) for row in csv.DictReader(file)]