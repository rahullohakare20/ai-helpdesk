from types import SimpleNamespace

import pytest

from helpdesk.domain.draft import Draft
from helpdesk.domain.verdicts import Grounding
from helpdesk.generation.drafter import draft_reply
from helpdesk.guardrails.output_checks import check_output
from helpdesk.guardrails.output_rules import rule_problems

ARTICLES = {"KB-007": "Refunds are reviewed within 5 working days."}


@pytest.mark.parametrize(
    "reply",
    [
        "I have forwarded this to our billing team.",
        "I\u2019ve escalated your case.",
        "Your refund has been processed.",
        "Our team is investigating.",
        "We will refund you.",
        "I will have our billing team review your records.",
        "You will hear from us within 2 hours.",
        "Write to sam@example.com",
    ],
)
def test_bad_replies_are_caught(reply):
    assert rule_problems(reply, ARTICLES)


def test_a_careful_reply_passes():
    reply = "Our team will check. Refunds are reviewed within five working days."

    assert rule_problems(reply, ARTICLES) == []


class FakeLLM:
    def __init__(self, *answers: str):
        self.answers = list(answers)
        self.prompts: list[str] = []

    def complete(self, prompt, **kwargs):
        self.prompts.append(prompt)
        return SimpleNamespace(text=self.answers.pop(0))


def make(reply: str) -> Draft:
    return Draft(kind="answer", reply=reply, article_ids=["KB-007"])


def test_the_judge_can_reject_what_rules_cannot_see():
    verdict = Grounding(supported=False, unsupported_claims=["bank delay"])
    llm = FakeLLM(verdict.model_dump_json())

    problems = check_output(make("A bank delay."), ARTICLES, "t", llm, "m")

    assert problems == ["unsupported: bank delay"]


def test_an_unreadable_verdict_rejects_the_draft():
    assert check_output(make("Hello"), ARTICLES, "t", FakeLLM("??"), "m")


def test_the_judge_is_not_called_when_rules_already_fail():
    llm = FakeLLM()

    check_output(make("We will refund you."), ARTICLES, "t", llm, "m")

    assert llm.prompts == []


def test_a_rejected_draft_is_redrafted_with_the_reason():
    llm = FakeLLM(
        make("We will refund you.").model_dump_json(),
        make("Our team will check.").model_dump_json(),
    )

    def check(draft):
        return rule_problems(draft.reply, ARTICLES)

    draft = draft_reply("s", "b", ARTICLES, [], llm, "m", check)

    assert draft.reply == "Our team will check."
    assert "makes a promise" in llm.prompts[1]
