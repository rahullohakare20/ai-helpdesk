"""How often do the rules fire on knowledge tickets, and on which ones?"""

from helpdesk.domain.labels import Triage
from helpdesk.ingestion.load import load_tickets
from helpdesk.ingestion.split import DATA, split_tickets
from helpdesk.triage.risk_rules import assess_risk


def main() -> None:
    tickets = load_tickets(DATA)
    split = split_tickets(tickets)
    pool = [t for t in tickets if split[t.ticket_id] == "knowledge"]
    any_labels = Triage(type="Request", queue="General Inquiry", priority="low")

    flagged: dict[str, list[str]] = {}
    total = 0
    for ticket in pool:
        reasons = assess_risk(ticket.subject, ticket.body, any_labels)
        total += bool(reasons)
        for reason in reasons:
            flagged.setdefault(reason, []).append(ticket.subject or ticket.body[:60])

    print(f"flagged {total} of {len(pool)} tickets ({total / len(pool):.0%})")
    for reason, subjects in flagged.items():
        print(f"\n{reason}: {len(subjects)}")
        for subject in subjects[:5]:
            print(f"  - {subject[:70]}")


if __name__ == "__main__":
    main()
