from types import SimpleNamespace

import pytest

from helpdesk.adapters.llm import GeminiLLM


def fake_client(text: str | None) -> SimpleNamespace:
    """Looks like the Google client, but calls nobody and costs nothing."""
    usage = SimpleNamespace(
        prompt_token_count=10, candidates_token_count=5, thoughts_token_count=2
    )
    response = SimpleNamespace(text=text, usage_metadata=usage)
    models = SimpleNamespace(generate_content=lambda **kwargs: response)
    return SimpleNamespace(models=models)


def test_reply_includes_token_counts():
    reply = GeminiLLM(fake_client("hello")).complete("hi", "be brief", "some-model")

    assert (reply.text, reply.input_tokens, reply.output_tokens) == ("hello", 10, 7)


def test_an_empty_answer_is_an_error():
    with pytest.raises(RuntimeError):
        GeminiLLM(fake_client(None)).complete("hi", "be brief", "some-model")