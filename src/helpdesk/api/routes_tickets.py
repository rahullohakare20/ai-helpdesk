import hashlib

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from helpdesk.api.auth import require_key
from helpdesk.api.dependencies import Repo, Workflow
from helpdesk.api.limits import RateLimit
from helpdesk.config import get_settings
from helpdesk.domain.record import Decision, TicketRecord
from helpdesk.guardrails.pii import mask_pii
from helpdesk.processing import after_customer_reply, to_record, waiting_for_worker

router = APIRouter(dependencies=[Depends(require_key)])
limit = RateLimit(limit=10, seconds=60)


class NewTicket(BaseModel):
    subject: str = Field(default="", max_length=300)
    body: str = Field(min_length=1, max_length=5000)  # limits cost per ticket


def in_background() -> bool:
    return get_settings().processing == "worker"


def found(repo, ticket_id: int) -> TicketRecord:
    ticket = repo.get(ticket_id)
    if ticket is None:
        raise HTTPException(404, "No such ticket")
    return ticket


@router.get("/tickets")
def all_tickets(repo: Repo) -> list[TicketRecord]:
    return repo.recent()


@router.get("/tickets/{ticket_id}")
def show(ticket_id: int, repo: Repo) -> TicketRecord:
    return found(repo, ticket_id)


@router.get("/tickets/{ticket_id}/history")
def history(ticket_id: int, repo: Repo) -> list[Decision]:
    found(repo, ticket_id)
    return repo.history(ticket_id)


@router.post("/tickets", dependencies=[Depends(limit)])
def submit(ticket: NewTicket, repo: Repo, workflow: Workflow) -> TicketRecord:
    text = f"{ticket.subject}\n{ticket.body}".replace("\r\n", "\n")
    fingerprint = hashlib.sha256(text.encode("utf-8")).hexdigest()
    existing = repo.find(fingerprint)
    if existing:  # a double click must not pay for the models twice
        return existing
    if in_background():
        record = waiting_for_worker(ticket.subject, ticket.body)
    else:
        result = workflow(ticket.subject, ticket.body)
        record = to_record(ticket.subject, ticket.body, result)
    return repo.add(fingerprint, record)


class CustomerReply(BaseModel):
    body: str = Field(min_length=1, max_length=3000)


@router.post("/tickets/{ticket_id}/reply", dependencies=[Depends(limit)])
def customer_reply(
    ticket_id: int, message: CustomerReply, repo: Repo, workflow: Workflow
) -> TicketRecord:
    ticket = found(repo, ticket_id)
    if ticket.status != "waiting_customer":
        raise HTTPException(409, "We are not waiting for the customer")

    # the whole conversation goes through every check again
    body = (
        f"{ticket.body}\n\nWe asked: {ticket.final_reply}"
        f"\n\nCustomer replied: {message.body}"
    )
    if in_background():
        record = waiting_for_worker(ticket.subject, body)
        record.priority = ticket.priority
    else:
        result = after_customer_reply(workflow(ticket.subject, body))
        record = to_record(ticket.subject, body, result)
    record.team = record.team or ticket.team

    saved = repo.follow_up(ticket_id, record, mask_pii(message.body)[0])
    if saved is None:
        raise HTTPException(409, "This ticket changed while we were working")
    return saved
