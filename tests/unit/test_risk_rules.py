import pytest

from helpdesk.domain.labels import Triage
from helpdesk.triage.risk_rules import assess_risk

TRIAGE = Triage(type="Request", queue="Product Support", priority="low")


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        ("I think someone has accessed our customer data.", "security"),
        ("We will take legal action.", "legal"),
        ("Our website has been down since morning.", "outage"),
    ],
)
def test_sensitive_tickets_are_flagged(body, reason):
    assert assess_risk("", body, TRIAGE) == [reason]


def test_a_routine_ticket_is_not_flagged():
    body = "Can you tell me how to export my monthly report? There is an issue."

    assert assess_risk("Report", body, TRIAGE) == []


def test_a_ticket_without_labels_goes_to_a_person():
    assert assess_risk("", "hello", None) == ["unlabelled"]
