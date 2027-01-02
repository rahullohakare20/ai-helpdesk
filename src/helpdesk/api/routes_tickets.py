from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from helpdesk.api.auth import require_key
from helpdesk.api.conversation import add_reply, open_ticket
from helpdesk.api.dependencies import Repo, Workflow
from helpdesk.api.limits import RateLimit
from helpdesk.domain.record import Decision, TicketRecord

router = APIRouter(dependencies=[Depends(require_key)])
limit = RateLimit(limit=10, seconds=60)


class NewTicket(BaseModel):
    subject: str = Field(default="", max_length=300)
    body: str = Field(min_length=1, max_length=5000)  # limits cost per ticket


def found(repo, ticket_id: int) -> TicketRecord:
    ticket = repo.get(ticket_id)
    if ticket is None:
        raise HTTPException(404, "No such ticket")
    return ticket


@router.get("/tickets")
def all_tickets(repo: Repo) -> list[TicketRecord]:
    return repo.recent()


class AiShare(BaseModel):
    sent_by_ai: int
    total: int


@router.get("/tickets/ai-share")  # before {ticket_id}, or it is read as an ID
def ai_share(repo: Repo) -> AiShare:
    sent, total = repo.ai_share()
    return AiShare(sent_by_ai=sent, total=total)


@router.get("/tickets/{ticket_id}")
def show(ticket_id: int, repo: Repo) -> TicketRecord:
    return found(repo, ticket_id)


@router.get("/tickets/{ticket_id}/history")
def history(ticket_id: int, repo: Repo) -> list[Decision]:
    found(repo, ticket_id)
    return repo.history(ticket_id)


@router.post("/tickets", dependencies=[Depends(limit)])
def submit(ticket: NewTicket, repo: Repo, workflow: Workflow) -> TicketRecord:
    return open_ticket(repo, workflow, ticket.subject, ticket.body)


class CustomerReply(BaseModel):
    body: str = Field(min_length=1, max_length=3000)


@router.post("/tickets/{ticket_id}/reply", dependencies=[Depends(limit)])
def customer_reply(
    ticket_id: int, message: CustomerReply, repo: Repo, workflow: Workflow
) -> TicketRecord:
    return add_reply(repo, workflow, found(repo, ticket_id), message.body)
