from datetime import datetime
from typing import Literal

from pydantic import BaseModel

# waiting_review: check the draft. needs_reply: a person writes it.
Status = Literal["waiting_review", "needs_reply", "waiting_customer", "replied"]
OPEN: tuple[Status, ...] = ("waiting_review", "needs_reply")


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
    created_at: datetime | None = None
