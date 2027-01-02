"""Fixed rules that decide what happens to a ticket. The model has no say here."""

from helpdesk.domain.draft import Draft
from helpdesk.domain.labels import Triage

# Which team owns each help article
TEAMS = {
    "KB-001": "Security",
    "KB-002": "Service Outages and Maintenance",
    "KB-003": "Technical Support",
    "KB-004": "Technical Support",
    "KB-005": "Product Support",
    "KB-006": "Product Support",
    "KB-007": "Billing and Payments",
    "KB-008": "Sales and Pre-Sales",
    "KB-101": "IT Support",
    "KB-102": "Billing and Payments",
    "KB-103": "Billing and Payments",
    "KB-104": "Product Support",
    "KB-105": "Product Support",
    "KB-106": "Product Support",
    "KB-107": "Billing and Payments",
    "KB-108": "IT Support",
    "KB-109": "Technical Support",
    "KB-110": "Customer Service",
}


# Risky tickets go to a department chosen by the reason, not by the model's guess
RISK_TEAMS = {
    "security": "Security",
    "injection": "Security",  # someone trying to trick the AI
    "legal": "Legal",
    "outage": "Service Outages and Maintenance",
}


def team_for_risk(reasons: list[str]) -> str | None:
    """Reasons look like "security" or "legal (AI)". Security wins over the rest."""
    words = {reason.split()[0] for reason in reasons}
    return next((team for name, team in RISK_TEAMS.items() if name in words), None)


def team_for(draft: Draft, triage: Triage) -> str:
    """The article used is a better guide to the team than the queue label."""
    for article_id in draft.article_ids:
        if article_id in TEAMS:
            return TEAMS[article_id]
    return triage.queue


def why_not_auto(
    draft: Draft,
    triage: Triage,
    auto_send: bool,
    used_backup: bool = False,
    safe_to_answer: bool = False,  # every article it cites is marked auto_answer
) -> str | None:
    """None means every rule allows it. Otherwise, the first rule that says no."""
    if not auto_send:
        return "auto-send is switched off"
    if used_backup:
        return "a backup model was used"
    if draft.kind == "answer" and not safe_to_answer:
        return "an agent must check answers from this help article"
    if triage.priority == "high":
        return "priority is high"
    return None
