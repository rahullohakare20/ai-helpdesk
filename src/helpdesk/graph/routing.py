"""Fixed rules that decide what happens to a ticket. The model has no say here."""

from helpdesk.domain.draft import Draft
from helpdesk.domain.labels import Triage

# Which team owns each help article
TEAMS = {
    "KB-001": "IT Support",
    "KB-002": "Service Outages and Maintenance",
    "KB-003": "Technical Support",
    "KB-004": "Technical Support",
    "KB-005": "Product Support",
    "KB-006": "Product Support",
    "KB-007": "Billing and Payments",
    "KB-008": "Sales and Pre-Sales",
}


def team_for(draft: Draft, triage: Triage) -> str:
    """The article used is a better guide to the team than the queue label."""
    for article_id in draft.article_ids:
        if article_id in TEAMS:
            return TEAMS[article_id]
    return triage.queue


def why_not_auto(
    draft: Draft, triage: Triage, auto_send: bool, used_backup: bool = False
) -> str | None:
    """None means every rule allows it. Otherwise, the first rule that says no."""
    if not auto_send:
        return "auto-send is switched off"
    if used_backup:
        return "a backup model was used"
    if draft.kind != "question":
        return "the reply gives an answer, not only a question"
    if triage.priority == "high":
        return "priority is high"
    return None
