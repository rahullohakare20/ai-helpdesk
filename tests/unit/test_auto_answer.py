"""When may an answer go out without a person?"""

import pytest
from test_workflow import run

from helpdesk.generation.drafter import is_auto_answer
from helpdesk.guardrails.auto_check import asks_for_a_person
from helpdesk.processing import to_record

HOW_TO = {"kind": "answer", "article": "KB-101"}


def test_only_marked_articles_may_answer_alone():
    assert is_auto_answer("KB-101")
    assert not is_auto_answer("KB-007")


def test_a_how_to_answer_is_sent_and_the_ticket_is_replied():
    result = run("How do I reset my password?", **HOW_TO)

    assert result["outcome"] == "auto_sent", result["reason"]
    assert to_record("", "q", result).status == "replied"


@pytest.mark.parametrize(
    "verdict",
    [
        {"supported": False},
        {"whole": False},
        {"staff": True},
    ],
)
def test_any_doubt_goes_to_a_person(verdict):
    assert run("How do I reset it?", **HOW_TO, **verdict)["outcome"] == "review"


def test_high_priority_is_still_reviewed():
    result = run("How do I reset it?", **HOW_TO, priority="high")

    assert result["outcome"] == "review"


@pytest.mark.parametrize(
    "ticket",
    [
        "I followed the reset steps and it still fails",
        "Can you give us a 40 percent discount?",
        "Please send my refund today",
    ],
)
def test_action_requests_are_never_sent_alone(ticket):
    assert asks_for_a_person(ticket)
    assert run(ticket, **HOW_TO)["outcome"] == "review"


def test_a_refund_question_is_not_a_refund_request():
    assert not asks_for_a_person("If I am owed a refund how many days until I see it?")
