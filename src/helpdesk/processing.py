"""Turn a workflow result into a stored ticket. Used by the API and the worker."""

from helpdesk.domain.record import TicketRecord
from helpdesk.guardrails.pii import mask_pii

STATUS = {
    "auto_sent": "waiting_customer",
    "review": "waiting_review",
    "manual": "needs_reply",
}


def to_record(subject: str, body: str, result: dict) -> TicketRecord:
    draft, triage = result.get("draft"), result.get("triage")
    outcome = result["outcome"]
    status = STATUS[outcome]
    if outcome == "auto_sent" and draft and draft.kind == "answer":
        status = "replied"
    return TicketRecord(
        # masked here too, so a failed workflow cannot leave raw data behind
        subject=mask_pii(subject)[0],
        body=mask_pii(body)[0],
        status=status,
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


def waiting_for_worker(subject: str, body: str) -> TicketRecord:
    """Saved at once, so the customer is not kept waiting for the models."""
    return TicketRecord(
        subject=mask_pii(subject)[0],
        body=mask_pii(body)[0],
        status="received",
        outcome="pending",
        reason="waiting for the AI",
    )


def after_customer_reply(result: dict) -> dict:
    """One automatic round only, so we can never loop asking questions."""
    if result["outcome"] != "auto_sent":
        return result
    return result | {
        "outcome": "review",
        "reason": "the customer has replied: a person takes it from here",
    }
