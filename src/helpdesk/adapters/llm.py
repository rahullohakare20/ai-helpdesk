import sys
import time

from google import genai
from google.genai import types
from pydantic import BaseModel

from helpdesk.config import get_settings


class LLMReply(BaseModel):
    """What the rest of the app gets back, whichever provider answered."""

    text: str
    model: str
    input_tokens: int
    output_tokens: int
    seconds: float


class GeminiLLM:
    def __init__(self, client=None):
        self.client = client or genai.Client(
            api_key=get_settings().gemini_api_key.get_secret_value(),
            http_options=types.HttpOptions(
                timeout=30_000,  # milliseconds: never wait forever
                # tries 3 times when busy (429) or the server fails (5xx)
                retry_options=types.HttpRetryOptions(attempts=3),
            ),
        )

    def complete(
        self,
        prompt: str,
        system: str,
        model: str,
        schema: type[BaseModel] | None = None,
    ) -> LLMReply:
        """With a schema, the model must answer as JSON of that shape."""
        started = time.perf_counter()
        response = self.client.models.generate_content(
            model=model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=system,
                response_mime_type="application/json" if schema else None,
                response_schema=schema,
            ),
        )
        if not response.text:
            raise RuntimeError("The model returned no text")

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
