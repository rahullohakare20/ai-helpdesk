from pathlib import Path

from pydantic import ValidationError

from helpdesk.domain.verdicts import RequestOnly

PROMPT = Path("prompts/request_only.md")


def only_asks_for_details(reply: str, llm, model: str) -> bool:
    """A second opinion before anything is sent without a person."""
    safe = reply.replace("<", "&lt;")
    answer = llm.complete(
        prompt=f"<draft>\n{safe}\n</draft>",
        system=PROMPT.read_text(encoding="utf-8"),
        model=model,
        schema=RequestOnly,
    )
    try:
        return RequestOnly.model_validate_json(answer.text).only_asks_for_details
    except ValidationError:
        return False  # unsure means a person checks it
