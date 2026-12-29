from typing import Literal, TypedDict

from helpdesk.domain.draft import Draft
from helpdesk.domain.labels import Triage

# auto_sent: the system handled it. review: a person checks the draft.
# manual: a person writes the reply.
Outcome = Literal["auto_sent", "review", "manual"]


class TicketState(TypedDict, total=False):
    """Everything known about one ticket. Each step adds to it."""

    subject: str
    body: str
    triage: Triage | None
    article_ids: list[str]
    draft: Draft | None
    outcome: Outcome
    reason: str
    team: str | None
    path: list[str]  # the steps this ticket went through
