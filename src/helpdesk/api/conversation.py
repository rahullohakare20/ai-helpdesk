"""A new ticket, or a customer's reply: the same rules whoever calls."""

import hashlib

from fastapi import HTTPException

from helpdesk.config import get_settings
from helpdesk.domain.record import CAN_REPLY, TicketRecord
from helpdesk.guardrails.pii import mask_pii
from helpdesk.guardrails.thanks import is_only_thanks
from helpdesk.processing import after_customer_reply, to_record, waiting_for_worker

MAX_CONVERSATION = 12000  # every round is sent to the models again


def in_background() -> bool:
    return get_settings().processing == "worker"


def check_daily_limit(repo) -> None:
    if repo.messages_today() >= get_settings().daily_message_limit:
        raise HTTPException(429, "The daily limit is reached. Try again tomorrow")


def open_ticket(
    repo, workflow, subject: str, body: str, customer_id: str | None = None
) -> TicketRecord:
    text = f"{subject}\n{body}".replace("\r\n", "\n")
    if customer_id:  # or two customers with the same words would share a ticket
        text = f"{customer_id}\n{text}"
    fingerprint = hashlib.sha256(text.encode("utf-8")).hexdigest()
    existing = repo.find(fingerprint)
    if existing:  # a double click must not pay for the models twice
        return existing
    check_daily_limit(repo)
    if in_background():
        record = waiting_for_worker(subject, body)
    else:
        record = to_record(subject, body, workflow(subject, body))
    return repo.add(fingerprint, record, customer_id)


def add_reply(repo, workflow, ticket: TicketRecord, message: str) -> TicketRecord:
    if ticket.status not in CAN_REPLY:
        raise HTTPException(409, "This ticket cannot take a reply right now")
    # only after an answer: after a question, "ok thanks" is not the end
    if ticket.status == "replied" and is_only_thanks(message):
        closed = repo.thank(ticket.id, message)
        if closed is None:
            raise HTTPException(409, "This ticket changed while we were working")
        return closed
    if len(ticket.body) > MAX_CONVERSATION:
        raise HTTPException(409, "This conversation is too long. Open a new ticket")
    check_daily_limit(repo)

    # the whole conversation goes through every check again
    body = (
        f"{ticket.body}\n\nWe replied: {ticket.final_reply}"
        f"\n\nCustomer replied: {message}"
    )
    if in_background():
        record = waiting_for_worker(ticket.subject, body)
        record.priority = ticket.priority
    else:
        result = after_customer_reply(workflow(ticket.subject, body))
        record = to_record(ticket.subject, body, result)
    record.team = record.team or ticket.team

    saved = repo.follow_up(ticket.id, record, mask_pii(message)[0])
    if saved is None:
        raise HTTPException(409, "This ticket changed while we were working")
    return saved
