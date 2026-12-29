"""What do the input checks do on knowledge tickets?"""

from collections import Counter

from helpdesk.guardrails.input_checks import check_input
from helpdesk.ingestion.load import load_tickets
from helpdesk.ingestion.split import DATA, split_tickets


def main() -> None:
    tickets = load_tickets(DATA)
    split = split_tickets(tickets)
    pool = [t for t in tickets if split[t.ticket_id] == "knowledge"]

    masked, reasons, examples = Counter(), Counter(), []
    for ticket in pool:
        check = check_input(ticket.subject, ticket.body)
        masked.update(check.masked)
        reasons.update(check.reasons)
        if check.reasons:
            examples.append((check.reasons, check.subject or check.body[:60]))

    print(f"tickets={len(pool)}")
    print("masked :", dict(masked))
    print("flagged:", dict(reasons))
    for why, subject in examples[:8]:
        print(f"  {why} {subject[:60]}")


if __name__ == "__main__":
    main()
