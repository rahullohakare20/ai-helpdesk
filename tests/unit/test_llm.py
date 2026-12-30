from types import SimpleNamespace

import httpx
import pytest

from helpdesk.adapters.llm import FallbackLLM, GeminiLLM, GroqLLM, LLMError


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


def test_a_provider_failure_becomes_our_own_error():
    def fail(**kwargs):
        raise httpx.ReadTimeout("too slow")

    client = SimpleNamespace(models=SimpleNamespace(generate_content=fail))

    with pytest.raises(LLMError):
        GeminiLLM(client).complete("hi", "be brief", "some-model")


def test_an_unfamiliar_network_error_still_reaches_the_backup():
    class NewLibraryTimeout(Exception):
        """Stands for an error type we have never heard of."""

    def fail(**kwargs):
        raise NewLibraryTimeout("too slow")

    broken = GeminiLLM(SimpleNamespace(models=SimpleNamespace(generate_content=fail)))
    body = {"choices": [{"message": {"content": "backup"}}], "usage": {}}
    llm = FallbackLLM(broken, groq_with(200, body), "small-model")

    assert llm.complete("hi", "be brief", "main-model").text == "backup"


def groq_with(status: int, body: dict) -> GroqLLM:
    transport = httpx.MockTransport(lambda r: httpx.Response(status, json=body))
    return GroqLLM(httpx.Client(transport=transport), api_key="test")


def test_groq_reply_is_read():
    body = {
        "choices": [{"message": {"content": "hello"}}],
        "usage": {"prompt_tokens": 4, "completion_tokens": 2},
    }

    reply = groq_with(200, body).complete("hi", "be brief", "m")

    assert (reply.text, reply.input_tokens, reply.output_tokens) == ("hello", 4, 2)


def test_groq_failure_becomes_our_own_error():
    with pytest.raises(LLMError):
        groq_with(503, {}).complete("hi", "be brief", "m")


def test_the_backup_takes_over_when_the_first_provider_fails():
    body = {"choices": [{"message": {"content": "backup"}}], "usage": {}}
    llm = FallbackLLM(groq_with(503, {}), groq_with(200, body), "small-model")

    reply = llm.complete("hi", "be brief", "main-model")

    assert (reply.text, reply.model) == ("backup", "small-model")


def test_when_both_fail_the_caller_is_told():
    llm = FallbackLLM(groq_with(503, {}), groq_with(503, {}), "small-model")

    with pytest.raises(LLMError):
        llm.complete("hi", "be brief", "main-model")
