from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from helpdesk.api.auth import require_key
from helpdesk.api.dependencies import Repo
from helpdesk.domain.labels import Queue
from helpdesk.domain.record import OPEN, TicketRecord

router = APIRouter(prefix="/reviews", dependencies=[Depends(require_key)])


class Approval(BaseModel):
    reply: str | None = Field(default=None, max_length=5000)  # empty: use the draft
    team: Queue | None = None  # empty: keep the suggested team


class Rejection(BaseModel):
    note: str = Field(min_length=3, max_length=500)  # why: we learn from this


def found(repo, ticket_id: int) -> TicketRecord:
    ticket = repo.get(ticket_id)
    if ticket is None:
        raise HTTPException(404, "No such ticket")
    return ticket


@router.get("")
def queue(repo: Repo) -> list[TicketRecord]:
    return repo.open_tickets()


@router.get("/{ticket_id}")
def show(ticket_id: int, repo: Repo) -> TicketRecord:
    return found(repo, ticket_id)


@router.post("/{ticket_id}/approve")
def approve(ticket_id: int, approval: Approval, repo: Repo) -> TicketRecord:
    ticket = found(repo, ticket_id)
    if ticket.status not in OPEN:
        raise HTTPException(409, "This ticket already has a reply")

    # a rejected or missing draft must never be sent by accident
    draft = ticket.draft_reply if ticket.status == "waiting_review" else None
    reply = (approval.reply or "").strip() or draft
    if not reply:
        raise HTTPException(422, "Write a reply: there is no draft to approve")

    if draft is None:
        action = "written"
    else:
        action = "approved" if reply == draft else "edited"
    asks = action == "approved" and ticket.draft_kind == "question"
    status = "waiting_customer" if asks else "replied"

    saved = repo.close(ticket_id, status, reply, approval.team, action)
    if saved is None:  # another agent got there first
        raise HTTPException(409, "This ticket already has a reply")
    return saved


@router.post("/{ticket_id}/reject")
def reject(ticket_id: int, rejection: Rejection, repo: Repo) -> TicketRecord:
    found(repo, ticket_id)
    saved = repo.reject(ticket_id, rejection.note)
    if saved is None:
        raise HTTPException(409, "There is no draft waiting for review")
    return saved


@router.post("/{ticket_id}/close")
def close_without_reply(
    ticket_id: int, rejection: Rejection, repo: Repo
) -> TicketRecord:
    found(repo, ticket_id)
    saved = repo.dismiss(ticket_id, rejection.note)
    if saved is None:
        raise HTTPException(409, "This ticket is not waiting for a person")
    return saved
