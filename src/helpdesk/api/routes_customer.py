"""What a customer may see and do: their own tickets and nothing internal."""

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from helpdesk.api.auth import require_customer
from helpdesk.api.conversation import add_reply, open_ticket
from helpdesk.api.dependencies import Repo, Workflow
from helpdesk.api.limits import RateLimit
from helpdesk.domain.record import TicketRecord

router = APIRouter(prefix="/customer/api")
CustomerId = Annotated[str, Depends(require_customer)]

per_browser = RateLimit(limit=5, seconds=60)
everyone = RateLimit(limit=20, seconds=60)

# the only actions whose text was really sent to the customer
FROM_SUPPORT = {"auto_sent", "approved", "edited", "written"}
STATE = {"waiting_customer": "your_turn", "replied": "answered", "closed": "closed"}


class Message(BaseModel):
    body: str = Field(min_length=1, max_length=2000)


class Line(BaseModel):
    sender: Literal["you", "support"]
    text: str
    at: datetime | None = None


class CustomerTicket(BaseModel):
    """Built field by field: reasons, drafts and priority can never slip out."""

    id: int
    state: Literal["waiting", "your_turn", "answered", "closed"]
    preview: str
    created_at: datetime | None = None
    messages: list[Line] = []


def first_message(ticket: TicketRecord) -> str:
    return ticket.body.split("\n\nWe replied: ")[0]


def summary(ticket: TicketRecord) -> CustomerTicket:
    return CustomerTicket(
        id=ticket.id,
        state=STATE.get(ticket.status, "waiting"),
        preview=first_message(ticket)[:60],
        created_at=ticket.created_at,
    )


def conversation(repo, ticket: TicketRecord) -> CustomerTicket:
    lines = [Line(sender="you", text=first_message(ticket), at=ticket.created_at)]
    for step in repo.history(ticket.id):
        if step.action == "customer_replied":
            lines.append(Line(sender="you", text=step.reply, at=step.created_at))
        elif step.action in FROM_SUPPORT and step.reply:
            lines.append(Line(sender="support", text=step.reply, at=step.created_at))
    return summary(ticket).model_copy(update={"messages": lines})


def mine(repo, ticket_id: int, customer_id: str) -> TicketRecord:
    ticket = repo.owned(ticket_id, customer_id)
    if ticket is None:  # the same answer for "not yours" and "does not exist"
        raise HTTPException(404, "No such ticket")
    return ticket


def slow_down(customer_id: str) -> None:
    if not (per_browser.allow(customer_id) and everyone.allow("all")):
        raise HTTPException(429, "Too many messages, try again in a minute")


@router.get("/tickets")
def my_tickets(customer: CustomerId, repo: Repo) -> list[CustomerTicket]:
    return [summary(t) for t in repo.for_customer(customer)]


@router.get("/tickets/{ticket_id}")
def my_ticket(ticket_id: int, customer: CustomerId, repo: Repo) -> CustomerTicket:
    return conversation(repo, mine(repo, ticket_id, customer))


@router.post("/tickets")
def send(
    message: Message, customer: CustomerId, repo: Repo, workflow: Workflow
) -> CustomerTicket:
    slow_down(customer)
    ticket = open_ticket(repo, workflow, "", message.body, customer)
    return conversation(repo, ticket)


@router.post("/tickets/{ticket_id}/reply")
def reply(
    ticket_id: int,
    message: Message,
    customer: CustomerId,
    repo: Repo,
    workflow: Workflow,
) -> CustomerTicket:
    slow_down(customer)
    ticket = mine(repo, ticket_id, customer)
    return conversation(repo, add_reply(repo, workflow, ticket, message.body))
