from datetime import datetime
from typing import Literal

from pydantic import BaseModel

# received, processing: the AI has not finished. closed: no reply was needed.
# waiting_review: check the draft. needs_reply: a person writes it.
Status = Literal[
    "received",
    "processing",
    "waiting_review",
    "needs_reply",
    "waiting_customer",
    "replied",
    "closed",
]
OPEN: tuple[Status, ...] = ("waiting_review", "needs_reply")
# the customer may write back after a question, and also after an answer
CAN_REPLY: tuple[Status, ...] = ("waiting_customer", "replied")


class TicketRecord(BaseModel):
    id: int = 0
    subject: str
    body: str
    status: Status
    outcome: str
    reason: str
    team: str | None = None
    priority: str | None = None
    path: list[str] = []
    draft_kind: str | None = None
    draft_reply: str | None = None
    article_ids: list[str] = []
    final_reply: str | None = None
    attempts: int = 0  # how often the worker has started on it
    created_at: datetime | None = None


class Decision(BaseModel):
    """One line of a ticket's history."""

    action: str
    reply: str | None = None
    note: str | None = None
    created_at: datetime | None = None
