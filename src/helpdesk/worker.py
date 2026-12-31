"""Process received tickets in the background: python -m helpdesk.worker

The database is the queue. Several workers can run: each takes different tickets.
"""

import logging
import time

from helpdesk.adapters.db import connect
from helpdesk.adapters.tickets_repo import TicketRepo
from helpdesk.adapters.tracing import setup_tracing
from helpdesk.api.dependencies import get_workflow, prepare_database
from helpdesk.processing import after_customer_reply, to_record

MAX_ATTEMPTS = 3
IDLE_SECONDS = 2
log = logging.getLogger("helpdesk.worker")


def process_one(repo, workflow) -> bool:
    """Handle one waiting ticket. False means there was nothing to do."""
    ticket = repo.claim()
    if ticket is None:
        return False
    if ticket.attempts > MAX_ATTEMPTS:  # it keeps failing: stop trying
        result = {"outcome": "manual", "reason": "error: the worker gave up"}
    else:
        result = workflow(ticket.subject, ticket.body)
        if repo.has_customer_reply(ticket.id):
            result = after_customer_reply(result)
    record = to_record(ticket.subject, ticket.body, result)
    record.team = record.team or ticket.team
    repo.finish(ticket.id, record)
    log.info("ticket %s: %s (%s)", ticket.id, record.status, record.reason)
    return True


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    setup_tracing()
    prepare_database()
    workflow = get_workflow()
    log.info("worker ready, waiting for tickets (Ctrl+C to stop)")
    while True:
        try:
            with connect(migrate=False) as conn:
                worked = process_one(TicketRepo(conn), workflow)
        except Exception:  # the ticket is picked up again later
            log.exception("could not process a ticket")
            worked = False
        if not worked:
            time.sleep(IDLE_SECONDS)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
