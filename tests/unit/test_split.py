import csv

from helpdesk.domain.ticket import Ticket
from helpdesk.ingestion.load import load_tickets
from helpdesk.ingestion.split import DATA, MANIFEST, split_tickets


def make_ticket(number: int, newline: str = "\n") -> Ticket:
    return Ticket(
        subject="Help",
        body=f"Line one{newline}ticket {number}",
        answer="ok",
        type="Incident",
        queue="IT Support",
        priority="low",
    )


def test_line_endings_do_not_change_the_id():
    assert make_ticket(1, "\n").ticket_id == make_ticket(1, "\r\n").ticket_id


def test_split_is_repeatable_and_order_independent():
    tickets = [make_ticket(n) for n in range(10)]

    assert split_tickets(tickets) == split_tickets(tickets[::-1])
    assert list(split_tickets(tickets).values()).count("test") == 2


def test_committed_manifest_matches_the_data():
    with MANIFEST.open(encoding="utf-8", newline="") as file:
        saved = {row["ticket_id"]: row["split"] for row in csv.DictReader(file)}

    assert saved == split_tickets(load_tickets(DATA))