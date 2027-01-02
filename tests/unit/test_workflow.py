import json
from types import SimpleNamespace

import pytest

from helpdesk.domain.chunk import Chunk
from helpdesk.graph.build import Services, build_graph, run_ticket

ASK = "Please send your invoice number."


class FakeLLM:
    """Answers by the shape it is asked for."""

    def __init__(
        self,
        priority="low",
        kind="question",
        only_asks=True,
        risk="none",
        article="KB-007",
        supported=True,
        whole=True,
        staff=False,
    ):
        check = {
            "supported_by_articles": supported,
            "answers_everything": whole,
            "needs_staff_action": staff,
        }
        self.answers = {
            "RiskCheck": f'{{"category": "{risk}"}}',
            "Triage": '{"type": "Request", "queue": "General Inquiry", '
            f'"priority": "{priority}"}}',
            "Draft": f'{{"kind": "{kind}", "reply": "{ASK}", '
            f'"article_ids": ["{article}"]}}',
            "Grounding": '{"supported": true, "unsupported_claims": []}',
            "Rewrite": '{"query": "charged twice"}',
            "AnswerCheck": json.dumps(check),
            "RequestOnly": f'{{"only_asks_for_details": {str(only_asks).lower()}}}',
        }

    def complete(self, schema, **kwargs):
        return SimpleNamespace(text=self.answers[schema.__name__])


class FakeSearch:
    def __init__(self, parent_id: str, similarity: float = 0.8):
        chunk = Chunk(
            chunk_id="c", parent_id=parent_id, source="article", title="t", text="t"
        )
        self.results = [(similarity, chunk)]

    def search(self, query, top_k):
        return self.results


def run(body="I was charged twice", auto=True, similarity=0.8, **llm):
    found = llm.get("article", "KB-007")
    fake = FakeLLM(**llm)
    services = Services(
        llm=fake,
        model="m",
        judge=fake,
        judge_model="j",
        articles=FakeSearch(found, similarity),
        tickets=FakeSearch("t1"),
        reranker=SimpleNamespace(rerank=lambda q, docs: [1.0] * len(docs)),
        past_answers={"t1": "Thank you."},
        auto_send=auto,
    )
    return run_ticket(build_graph(services), "Billing", body)


def test_a_safe_question_is_handled_automatically():
    result = run()

    assert result["outcome"] == "auto_sent"
    assert result["team"] == "Billing and Payments"


def test_switch_off_means_a_person_reviews():
    assert run(auto=False)["outcome"] == "review"


def test_high_priority_is_reviewed():
    assert run(priority="high")["outcome"] == "review"


def test_an_answer_is_reviewed():
    assert run(kind="answer")["outcome"] == "review"


def test_advice_inside_a_question_is_reviewed():
    assert run(only_asks=False)["outcome"] == "review"


def test_risky_ticket_stops_before_drafting():
    result = run(body="Someone hacked our account")

    assert result["outcome"] == "manual"
    assert result["path"] == ["input", "triage", "risk"]


def test_weak_evidence_goes_to_a_person():
    result = run(similarity=0.3)

    assert result["outcome"] == "manual"
    assert result["path"][-2:] == ["rewrite", "evidence"]


def test_personal_data_is_masked_inside_the_workflow():
    assert run(body="charged twice, sam@example.com")["body"].endswith("[EMAIL]")


def test_a_crash_hands_the_ticket_to_a_person():
    result = run_ticket(build_graph(None), "s", "I was charged twice")

    assert result["outcome"] == "manual"


class SecondTimeLucky:
    """Finds nothing good at first, then a match after the rewrite."""

    def __init__(self):
        self.queries: list[str] = []

    def search(self, query, top_k):
        self.queries.append(query)
        similarity = 0.3 if len(self.queries) == 1 else 0.8
        return FakeSearch("KB-007", similarity).results


def test_a_weak_search_is_reworded_once():
    fake, search = FakeLLM(), SecondTimeLucky()
    services = Services(
        llm=fake,
        model="m",
        judge=fake,
        judge_model="j",
        articles=search,
        tickets=FakeSearch("t1"),
        reranker=SimpleNamespace(rerank=lambda q, docs: [1.0] * len(docs)),
        past_answers={"t1": "Thank you."},
    )

    result = run_ticket(build_graph(services), "Billing", "money gone two times")

    assert search.queries[1] == "charged twice"
    assert "rewrite" in result["path"]
    assert result["outcome"] == "review"


def test_the_model_can_flag_what_the_rules_miss():
    result = run(body="a stranger got into my profile", risk="security")

    assert result["outcome"] == "manual"
    assert result["reason"] == "risk: security (AI)"


@pytest.mark.parametrize(
    ("body", "team"),
    [
        ("Someone hacked our account", "Security"),
        ("I will take legal action", "Legal"),
        ("Your website is down", "Service Outages and Maintenance"),
    ],
)
def test_risky_tickets_reach_the_right_department(body, team):
    assert run(body=body)["team"] == team
