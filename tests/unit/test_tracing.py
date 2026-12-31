import os
from types import SimpleNamespace

from helpdesk.adapters.tracing import setup_tracing, shown_output
from helpdesk.config import get_settings
from helpdesk.graph.build import run_ticket


def test_the_workflow_only_ever_receives_masked_text():
    seen = []

    class Graph:
        def invoke(self, state, config):
            seen.append(state)
            return state

    run_ticket(Graph(), "from a@b.com", "my mail is sam@example.com")

    assert seen[0]["subject"] == "from [EMAIL]"
    assert seen[0]["body"] == "my mail is [EMAIL]"


def test_tracing_stays_off_without_a_key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "x")
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    monkeypatch.setenv("LANGSMITH_API_KEY", "")
    monkeypatch.chdir(os.path.dirname(__file__))  # ignore any real .env
    get_settings.cache_clear()

    assert setup_tracing() is False
    get_settings.cache_clear()


def test_tokens_are_reported_in_the_form_langsmith_counts():
    reply = SimpleNamespace(text="hi", input_tokens=10, output_tokens=3)

    assert shown_output(reply)["usage_metadata"]["total_tokens"] == 13
