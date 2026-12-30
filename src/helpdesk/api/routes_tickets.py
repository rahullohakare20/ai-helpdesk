import hashlib

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from helpdesk.api.auth import require_key
from helpdesk.api.dependencies import Repo, Workflow
from helpdesk.api.limits import RateLimit
from helpdesk.domain.record import TicketRecord
from helpdesk.guardrails.pii import mask_pii

router = APIRouter(dependencies=[Depends(require_key)])
limit = RateLimit(limit=10, seconds=60)
STATUS = {
    "auto_sent": "waiting_customer",
    "review": "waiting_review",
    "manual": "needs_reply",
}


class NewTicket(BaseModel):
    subject: str = Field(default="", max_length=300)
    body: str = Field(min_length=1, max_length=5000)  # limits cost per ticket


def to_record(ticket: NewTicket, result: dict) -> TicketRecord:
    draft, triage = result.get("draft"), result.get("triage")
    outcome = result["outcome"]
    return TicketRecord(
        # masked here too, so a failed workflow cannot leave raw data behind
        subject=mask_pii(ticket.subject)[0],
        body=mask_pii(ticket.body)[0],
        status=STATUS[outcome],
        outcome=outcome,
        reason=result["reason"],
        team=result.get("team") or (triage.queue if triage else None),
        priority=triage.priority if triage else None,
        path=result.get("path", []),
        draft_kind=draft.kind if draft else None,
        draft_reply=draft.reply if draft else None,
        article_ids=draft.article_ids if draft else [],
        final_reply=draft.reply if outcome == "auto_sent" else None,
    )


@router.post("/tickets", dependencies=[Depends(limit)])
def submit(ticket: NewTicket, repo: Repo, workflow: Workflow) -> TicketRecord:
    text = f"{ticket.subject}\n{ticket.body}".replace("\r\n", "\n")
    fingerprint = hashlib.sha256(text.encode("utf-8")).hexdigest()
    existing = repo.find(fingerprint)
    if existing:  # a double click must not pay for the models twice
        return existing
    result = workflow(ticket.subject, ticket.body)
    return repo.add(fingerprint, to_record(ticket, result))


class CustomerReply(BaseModel):
    body: str = Field(min_length=1, max_length=3000)


@router.post("/tickets/{ticket_id}/reply", dependencies=[Depends(limit)])
def customer_reply(
    ticket_id: int, message: CustomerReply, repo: Repo, workflow: Workflow
) -> TicketRecord:
    ticket = repo.get(ticket_id)
    if ticket is None:
        raise HTTPException(404, "No such ticket")
    if ticket.status != "waiting_customer":
        raise HTTPException(409, "We are not waiting for the customer")

    # the whole conversation goes through every check again
    body = (
        f"{ticket.body}\n\nWe asked: {ticket.final_reply}"
        f"\n\nCustomer replied: {message.body}"
    )
    result = workflow(ticket.subject, body)
    if result["outcome"] == "auto_sent":  # one automatic round only, never a loop
        result = result | {
            "outcome": "review",
            "reason": "the customer has replied: a person takes it from here",
        }
    record = to_record(
        NewTicket.model_construct(subject=ticket.subject, body=body), result
    )
    record.team = record.team or ticket.team

    saved = repo.follow_up(ticket_id, record, mask_pii(message.body)[0])
    if saved is None:
        raise HTTPException(409, "This ticket changed while we were working")
    return saved
