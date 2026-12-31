import logging
import sys
import time
from contextvars import ContextVar

import httpx
from google import genai
from google.genai import types
from pydantic import BaseModel

from helpdesk.adapters.tracing import name_model, traced
from helpdesk.config import get_settings

log = logging.getLogger(__name__)


class LLMReply(BaseModel):
    """What the rest of the app gets back, whichever provider answered."""

    text: str
    model: str
    input_tokens: int
    output_tokens: int
    seconds: float


# Backups used while handling the current ticket. None: nobody is watching.
BACKUPS_USED: ContextVar[list[str] | None] = ContextVar("backups", default=None)


# Every reply for the current ticket, so we can count tokens. None: not counting.
USAGE: ContextVar[list | None] = ContextVar("usage", default=None)


def record(reply):
    calls = USAGE.get()
    if calls is not None:
        calls.append(reply)
    return reply


class LLMError(RuntimeError):
    """The provider failed. Callers hand the ticket to a person."""


class GeminiLLM:
    def __init__(self, client=None):
        self.client = client or genai.Client(
            api_key=get_settings().gemini_api_key.get_secret_value(),
            http_options=types.HttpOptions(
                timeout=30_000,  # milliseconds: never wait forever
                # one more try when busy, then the backup provider takes over
                retry_options=types.HttpRetryOptions(attempts=2),
            ),
        )

    @traced("gemini")
    def complete(
        self,
        prompt: str,
        system: str,
        model: str,
        schema: type[BaseModel] | None = None,
    ) -> LLMReply:
        """With a schema, the model must answer as JSON of that shape."""
        name_model("google_genai", model)
        started = time.perf_counter()
        try:
            response = self.client.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system,
                    response_mime_type="application/json" if schema else None,
                    response_schema=schema,
                ),
            )
        # Any failure inside Google's library means "the provider failed". Naming
        # error types broke when the library changed its network package.
        except Exception as error:
            raise LLMError(f"{model}: {error}") from error
        if not response.text:
            raise LLMError("The model returned no text")

        usage = response.usage_metadata
        return LLMReply(
            text=response.text,
            model=model,
            input_tokens=usage.prompt_token_count or 0,
            # hidden "thinking" tokens are billed as output too
            output_tokens=(usage.candidates_token_count or 0)
            + (usage.thoughts_token_count or 0),
            seconds=round(time.perf_counter() - started, 2),
        )


class GroqLLM:
    """Second provider, same interface. Used for the judge."""

    URL = "https://api.groq.com/openai/v1/chat/completions"

    def __init__(self, client: httpx.Client | None = None, api_key: str = ""):
        if not api_key:
            key = get_settings().groq_api_key
            api_key = key.get_secret_value() if key else ""
        self.api_key = api_key
        self.client = client or httpx.Client(timeout=30)

    @traced("groq")
    def complete(
        self,
        prompt: str,
        system: str,
        model: str,
        schema: type[BaseModel] | None = None,
    ) -> LLMReply:
        name_model("groq", model)
        if not self.api_key:
            raise LLMError("GROQ_API_KEY is not set")
        request = {
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
        }
        if schema:
            request["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": schema.__name__,
                    "schema": schema.model_json_schema(),
                },
            }
        started = time.perf_counter()
        headers = {"Authorization": f"Bearer {self.api_key}"}
        try:
            response = self.client.post(self.URL, json=request, headers=headers)
            response.raise_for_status()
            data = response.json()
            text = data["choices"][0]["message"]["content"]
            usage = data["usage"]
        except (httpx.HTTPError, ValueError, KeyError, IndexError) as error:
            raise LLMError(f"{model}: {error}") from error
        if not text:
            raise LLMError("The model returned no text")
        return LLMReply(
            text=text,
            model=model,
            input_tokens=usage.get("prompt_tokens", 0),
            output_tokens=usage.get("completion_tokens", 0),
            seconds=round(time.perf_counter() - started, 2),
        )


class FallbackLLM:
    """Try the first provider. If it fails, ask the backup, once."""

    def __init__(self, primary, backup, backup_model: str):
        self.primary, self.backup, self.backup_model = primary, backup, backup_model

    def complete(
        self,
        prompt: str,
        system: str,
        model: str,
        schema: type[BaseModel] | None = None,
    ) -> LLMReply:
        try:
            return record(self.primary.complete(prompt, system, model, schema))
        except LLMError as error:
            log.warning("using backup %s: %s", self.backup_model, str(error)[:120])
            used = BACKUPS_USED.get()
            if used is not None:
                used.append(self.backup_model)
            return record(
                self.backup.complete(prompt, system, self.backup_model, schema)
            )


def with_backup(model: str, backup_model: str) -> FallbackLLM:
    return FallbackLLM(llm_for(model), llm_for(backup_model), backup_model)


def llm_for(model: str) -> GeminiLLM | GroqLLM:
    """The model's name decides which provider serves it."""
    return GeminiLLM() if model.startswith("gemini") else GroqLLM()


def main() -> None:
    question = " ".join(sys.argv[1:]) or "In one sentence, what is a helpdesk?"
    reply = GeminiLLM().complete(
        prompt=question,
        system="You are a support assistant. Answer briefly.",
        model=get_settings().triage_model,
    )
    print(reply.text)
    print(
        f"\n{reply.model} | in={reply.input_tokens} "
        f"out={reply.output_tokens} | {reply.seconds}s"
    )


if __name__ == "__main__":
    main()
