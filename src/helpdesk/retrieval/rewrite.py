from pathlib import Path

from pydantic import ValidationError

from helpdesk.domain.verdicts import Rewrite
from helpdesk.triage.classifier import wrap_ticket

PROMPT = Path("prompts/rewrite.md")


def rewrite_query(subject: str, body: str, llm, model: str) -> str | None:
    """Say the problem in other words. None means: no usable rewrite."""
    answer = llm.complete(
        prompt=wrap_ticket(subject, body),
        system=PROMPT.read_text(encoding="utf-8"),
        model=model,
        schema=Rewrite,
    )
    try:
        return Rewrite.model_validate_json(answer.text).query.strip() or None
    except ValidationError:
        return None
